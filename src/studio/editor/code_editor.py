"""One file in one tab: line numbers, current-line shade, 4-space indent."""

from pathlib import Path

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeyEvent, QPainter, QTextCursor
from PySide6.QtWidgets import QPlainTextDocumentLayout, QPlainTextEdit, QWidget

from .. import files, theme
from .highlighter import RamenHighlighter

INDENT = 4
AUTO_SAVE_MS = 1000  # quiet time after the last key press
TOP_PADDING = 14
NUMBER_LEFT = 16
NUMBER_COLUMN = 38  # from the number to the code, for up to three digits


class CodeLayout(QPlainTextDocumentLayout):
    """Gives every line the height of the design, with the text in the middle."""

    line_height = round(theme.TEXT_SIZE * theme.LINE_GAP / 10)

    def blockBoundingRect(self, block):
        rect = super().blockBoundingRect(block)
        layout = block.layout()
        if rect.isEmpty() or layout is None or not layout.lineCount():
            return rect
        for index in range(layout.lineCount()):
            line = layout.lineAt(index)
            top = index * self.line_height + (self.line_height - line.height()) // 2
            if line.y() != top:
                line.setPosition(QPointF(line.x(), top))
        rect.setHeight(layout.lineCount() * self.line_height)
        return rect


class Gutter(QWidget):
    def __init__(self, editor: "CodeEditor"):
        super().__init__(editor)
        self.editor = editor

    def paintEvent(self, event):
        editor = self.editor
        painter = QPainter(self)
        painter.setFont(editor.font())
        current = editor.textCursor().blockNumber()
        block = editor.firstVisibleBlock()
        top = editor.blockBoundingGeometry(block).translated(editor.contentOffset()).top()
        top += TOP_PADDING
        while block.isValid() and top <= event.rect().bottom():
            height = editor.blockBoundingRect(block).height()
            if block.blockNumber() == current:
                painter.fillRect(QRectF(0, top, self.width(), height), QColor(theme.RAISED))
            painter.setPen(QColor(theme.MUTED))
            painter.drawText(
                QRectF(NUMBER_LEFT, top, self.width() - NUMBER_LEFT, editor.line_height),
                Qt.AlignmentFlag.AlignVCenter,
                str(block.blockNumber() + 1),
            )
            top += height
            block = block.next()


class CodeEditor(QPlainTextEdit):
    idle = Signal()  # typing has stopped: time to auto save

    def __init__(self, path: Path | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("codeEditor")
        document = self.document()
        layout = CodeLayout(document)
        document.setDocumentLayout(layout)
        document.setDocumentMargin(0)
        self.line_height = layout.line_height
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)

        self.path = None
        self.newline = "\n"
        self.bom = False
        self.disk: bytes | None = None  # the file as we last read or wrote it
        self.highlighter = RamenHighlighter(document)
        if path is not None:
            self.load(path)

        self.gutter = Gutter(self)
        self.blockCountChanged.connect(lambda _=0: self._place_gutter())
        self.updateRequest.connect(self._scroll_gutter)
        self.cursorPositionChanged.connect(self._repaint_lines)

        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(AUTO_SAVE_MS)
        self.timer.timeout.connect(self.idle)
        self.textChanged.connect(self._typed)
        document.clearUndoRedoStacks()  # setting up the document is not an edit
        document.setModified(False)
        self._revision = document.revision()
        self.ensurePolished()
        self._place_gutter()

    # File

    def load(self, path: Path) -> None:
        content = files.read(path)  # raises before anything changes
        self.newline, self.bom, self.disk = content.newline, content.bom, content.data
        self.setPlainText(content.text)
        self.document().setModified(False)
        self.set_path(path)

    def save(self, path: Path | None = None) -> None:
        """Write to `path`, or to the file's own path. Raises files.FileError."""
        target = path or self.path
        self.disk = files.write(target, self.text(), self.newline, self.bom)
        self.timer.stop()
        self.set_path(target)
        self.document().setModified(False)

    def set_path(self, path: Path | None) -> None:
        self.path = path
        colored = path is None or path.suffix == ".rmn"
        if colored != (self.highlighter.document() is not None):
            self.highlighter.setDocument(self.document() if colored else None)

    def text(self) -> str:
        # Not toPlainText(): that turns non-breaking spaces into plain ones.
        return self.document().toRawText().replace("\u2029", "\n")

    def changed_on_disk(self) -> bool:
        """Did something else change or remove the file since we read it?"""
        return self.path is not None and files.on_disk(self.path) != self.disk

    def is_modified(self) -> bool:
        return self.document().isModified()

    def _typed(self) -> None:
        # textChanged also fires when only the colors change.
        if self.document().revision() != self._revision:
            self._revision = self.document().revision()
            self.timer.start()

    # Lines

    def gutter_width(self) -> int:
        digits = len(str(self.blockCount()))
        extra = max(0, digits - 3) * self.fontMetrics().horizontalAdvance("9")
        return NUMBER_LEFT + NUMBER_COLUMN + extra

    def _place_gutter(self) -> None:
        width = self.gutter_width()
        self.setViewportMargins(width, TOP_PADDING, 0, 0)
        area = self.contentsRect()
        self.gutter.setGeometry(area.left(), area.top(), width, area.height())

    def _scroll_gutter(self, rect, scrolled: int) -> None:
        self.gutter.update()

    def _repaint_lines(self) -> None:
        self.viewport().update()
        self.gutter.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_gutter()

    def paintEvent(self, event):
        block = self.textCursor().block()
        line = self.blockBoundingGeometry(block).translated(self.contentOffset())
        painter = QPainter(self.viewport())
        painter.fillRect(
            QRectF(0, line.top(), self.viewport().width(), line.height()), QColor(theme.RAISED)
        )
        painter.end()
        super().paintEvent(event)

    def go_to_line(self, number: int) -> None:
        block = self.document().findBlockByNumber(max(1, min(number, self.blockCount())) - 1)
        self.setTextCursor(QTextCursor(block))
        self.centerCursor()

    def select_line(self) -> None:
        """Select the whole line; again, to take the next line too."""
        cursor = self.textCursor()
        start, end = cursor.selectionStart(), cursor.selectionEnd()
        cursor.setPosition(start)
        cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock)
        anchor = cursor.position()
        cursor.setPosition(end)
        if not cursor.movePosition(QTextCursor.MoveOperation.NextBlock):
            cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock)
        new_end = cursor.position()
        cursor.setPosition(anchor)
        cursor.setPosition(new_end, QTextCursor.MoveMode.KeepAnchor)
        self.setTextCursor(cursor)

    # Keys

    def event(self, event):
        # Qt's editor would take Ctrl+K (delete to line end) from "Ctrl+K Ctrl+O".
        if (
            event.type() == QEvent.Type.ShortcutOverride
            and event.key() == Qt.Key.Key_K
            and event.modifiers() == Qt.KeyboardModifier.ControlModifier
        ):
            event.ignore()
            return True
        return super().event(event)

    def keyPressEvent(self, event: QKeyEvent):
        key = event.key()
        ctrl = event.modifiers() & Qt.KeyboardModifier.ControlModifier
        if self.isReadOnly() or ctrl:
            super().keyPressEvent(event)
        elif key == Qt.Key.Key_Tab:
            self._indent()
        elif key == Qt.Key.Key_Backtab:
            self._shift_lines(-1)
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._new_line()  # also for Shift+Enter, which would add a hidden character
        elif key != Qt.Key.Key_Backspace or not self._unindent_before_cursor():
            super().keyPressEvent(event)

    def _indent(self) -> None:
        cursor = self.textCursor()
        document = self.document()
        first = document.findBlock(cursor.selectionStart())
        if cursor.hasSelection() and first != document.findBlock(cursor.selectionEnd()):
            self._shift_lines(1)
            return
        column = cursor.selectionStart() - first.position()
        cursor.insertText(" " * (INDENT - column % INDENT))

    def _shift_lines(self, direction: int) -> None:
        cursor = self.textCursor()
        document = self.document()
        start, end = cursor.selectionStart(), cursor.selectionEnd()
        block = document.findBlock(start)
        last = document.findBlock(end)
        if end > start and end == last.position():  # the last line is not really selected
            last = last.previous()
        edit = QTextCursor(document)
        edit.beginEditBlock()
        while block.isValid() and block.blockNumber() <= last.blockNumber():
            edit.setPosition(block.position())
            if direction > 0:
                edit.insertText(" " * INDENT)
            else:
                spaces = len(block.text()) - len(block.text().lstrip(" "))
                edit.setPosition(
                    block.position() + min(spaces, INDENT), QTextCursor.MoveMode.KeepAnchor
                )
                edit.removeSelectedText()
            block = block.next()
        edit.endEditBlock()

    def _new_line(self) -> None:
        cursor = self.textCursor()
        block = self.document().findBlock(cursor.selectionStart())
        before = block.text()[: cursor.selectionStart() - block.position()]
        indent = before[: len(before) - len(before.lstrip(" "))]
        if before.split("#")[0].rstrip().endswith(":"):
            indent += " " * INDENT
        cursor.insertText("\n" + indent)
        self.setTextCursor(cursor)
        self.ensureCursorVisible()

    def _unindent_before_cursor(self) -> bool:
        cursor = self.textCursor()
        column = cursor.positionInBlock()
        before = cursor.block().text()[:column]
        if cursor.hasSelection() or not column or before.strip(" "):
            return False
        count = column % INDENT or INDENT
        cursor.setPosition(cursor.position() - count, QTextCursor.MoveMode.KeepAnchor)
        cursor.removeSelectedText()
        return True
