"""One file in one tab: line numbers, current-line shade, 4-space indent."""

import html
from pathlib import Path

from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeyEvent, QPainter, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QPlainTextDocumentLayout,
    QPlainTextEdit,
    QTextEdit,
    QToolTip,
    QWidget,
)

from .. import files, theme
from .highlighter import RamenHighlighter
from .hover import type_text

INDENT = 4
AUTO_SAVE_MS = 1000  # quiet time after the last key press
TOP_PADDING = 14
NUMBER_LEFT = 16
NUMBER_COLUMN = 38  # from the number to the code, for up to three digits
DOT = 6  # the red dot before the number of a line with an error


def utf16_offset(text: str, column: int) -> int:
    """Where Qt has the character that ramen calls `column` (from 1) of this line.

    ramen counts characters; Qt counts UTF-16 units, so an emoji is 1 and 2.
    """
    return len(text[: max(column - 1, 0)].encode("utf-16-le", errors="surrogatepass")) // 2


def underline_span(text: str, column: int) -> tuple[int, int]:
    """(first, after last) Qt position to underline: the word or sign at `column`."""
    if not text:
        return 0, 0
    start = min(max(column - 1, 0), len(text) - 1)  # past the end: the last one
    end = start + 1
    if text[start].isalnum() or text[start] == "_":
        while end < len(text) and (text[end].isalnum() or text[end] == "_"):
            end += 1
    return utf16_offset(text, start + 1), utf16_offset(text, end + 1)


def tip(problems) -> str:
    """The hover text: message and fix."""
    parts = []
    for problem in problems:
        text = f"{problem.type}: {problem.message}"
        if problem.fix:
            text += f"\nFix: {problem.fix}"
        parts.append(text)
    # As a rich text, so that Qt wraps it and never reads the message as HTML.
    return f"<p style='white-space: pre-wrap'>{html.escape(chr(10).join(parts))}</p>"


class CodeLayout(QPlainTextDocumentLayout):
    """Gives every line its height (text size times line gap), with the text in the middle."""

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

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:
            block = self.editor.cursorForPosition(QPoint(0, event.pos().y() - TOP_PADDING)).block()
            found = [p for c, p in self.editor.marks if c.blockNumber() == block.blockNumber()]
            if found:
                QToolTip.showText(event.globalPos(), tip(found), self)
            else:
                QToolTip.hideText()
            return True
        return super().event(event)

    def paintEvent(self, event):
        editor = self.editor
        marked = {cursor.blockNumber() for cursor, _ in editor.marks}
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
            if block.blockNumber() in marked:
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(theme.RED))
                middle = top + (editor.line_height - DOT) / 2
                painter.drawEllipse(QRectF((NUMBER_LEFT - DOT) / 2, middle, DOT, DOT))
            top += height
            block = block.next()


class CodeEditor(QPlainTextEdit):
    idle = Signal()  # typing has stopped: time to auto save
    saved = Signal()

    def __init__(self, path: Path | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("codeEditor")
        document = self.document()
        layout = CodeLayout(document)
        document.setDocumentLayout(layout)
        document.setDocumentMargin(0)
        self.code_layout = layout
        self.line_height = layout.line_height
        self.text_size = theme.TEXT_SIZE
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)

        self.path = None
        self.view = None  # the key of a read-only view tab, see show_text
        self.view_language = ""
        self.newline = "\n"
        self.bom = False
        self.disk: bytes | None = None  # the file as we last read or wrote it
        self.checked = None  # the last answer of `ramen check`, see problems.py
        self.marks: list = []  # (cursor over the underlined text, problem)
        self.marked: list | None = []  # the problems last given to set_problems
        self.facts = None  # the last good answer of `ramen types`, see insight.py
        self.facts_of: tuple | None = None  # the (path, text) it is about
        self.facts_note = ""  # why there is no newer one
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
        self.saved.emit()

    def show_text(self, text: str) -> None:
        """Become, or renew, a read-only view of `text` without RAMEN's colors."""
        self.highlighter.setDocument(None)
        self.setReadOnly(True)
        self.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        self.setPlainText(text)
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

    def set_text_size(self, size: int, line_gap: int) -> None:
        """The two editor settings. A line gap of 20 means lines twice the text size."""
        height = round(size * line_gap / 10)
        if (size, height) == (self.text_size, self.line_height):
            return
        self.text_size, self.line_height = size, height
        self.code_layout.line_height = height
        self.setStyleSheet(f"QPlainTextEdit#codeEditor {{ font-size: {size}px; }}")
        self.ensurePolished()
        self.document().markContentsDirty(0, self.document().characterCount())
        self._place_gutter()
        self._repaint_lines()

    def gutter_width(self) -> int:
        digits = len(str(self.blockCount()))
        extra = max(0, digits - 3) * self.fontMetrics().horizontalAdvance("9")
        column = round(NUMBER_COLUMN * self.text_size / theme.TEXT_SIZE)
        return NUMBER_LEFT + column + extra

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

    # Errors

    def position_of(self, line: int, column: int) -> int:
        """The Qt position of ramen's line and column."""
        block = self.document().findBlockByNumber(max(1, min(line, self.blockCount())) - 1)
        offset = utf16_offset(block.text(), column)
        return block.position() + min(offset, block.length() - 1)

    def set_problems(self, problems: list) -> None:
        """Underline these errors. The underlines then move with the text."""
        style = QTextCharFormat()
        style.setUnderlineStyle(QTextCharFormat.UnderlineStyle.WaveUnderline)
        style.setUnderlineColor(QColor(theme.RED))
        self.marked = list(problems)
        self.marks, selections = [], []
        for problem in problems:
            if problem.line is None or problem.line > self.blockCount():
                continue
            block = self.document().findBlockByNumber(problem.line - 1)
            start, end = underline_span(block.text(), problem.column or 1)
            cursor = QTextCursor(self.document())
            cursor.setPosition(block.position() + start)
            cursor.setPosition(block.position() + end, QTextCursor.MoveMode.KeepAnchor)
            selection = QTextEdit.ExtraSelection()
            selection.cursor, selection.format = cursor, style
            selections.append(selection)
            self.marks.append((cursor, problem))
        self.setExtraSelections(selections)
        self.gutter.update()

    def problems_at(self, point: QPoint) -> list:
        """The errors underlined under this point of the text."""
        found = []
        for cursor, problem in self.marks:
            edge = QTextCursor(cursor)
            edge.setPosition(cursor.selectionStart())
            left = self.cursorRect(edge)
            edge.setPosition(cursor.selectionEnd())
            area = left.united(self.cursorRect(edge)).adjusted(-2, -3, 2, 3)
            if area.contains(point):
                found.append(problem)
        return found

    def type_at(self, point: QPoint) -> str | None:
        """"name: type" for what is under this point, if its line is as ramen saw it."""
        if not self.facts_of or self.facts_of[0] != self.path:
            return None
        cursor = self.cursorForPosition(point)
        block = cursor.block()
        position = cursor.positionInBlock()
        if point.x() < self.cursorRect(cursor).left():
            position -= 1  # the nearest place between characters was after this one
        area = self.blockBoundingGeometry(block).translated(self.contentOffset())
        if not (0 <= position < block.length() - 1 and area.top() <= point.y() < area.bottom()):
            return None
        lines = self.facts_of[1].split("\n")
        number = block.blockNumber()
        if number >= len(lines) or lines[number] != block.text():
            return None
        units = block.text().encode("utf-16-le", errors="surrogatepass")[: 2 * position]
        index = len(units.decode("utf-16-le", errors="ignore"))  # Qt's units to characters
        return type_text(self.facts.typed, lines, number + 1, index)

    def viewportEvent(self, event):
        if event.type() == QEvent.Type.ToolTip:
            if found := self.problems_at(event.pos()):
                QToolTip.showText(event.globalPos(), tip(found), self.viewport())
            elif found := self.type_at(event.pos()):
                text = f"<p style='white-space: pre-wrap'>{html.escape(found)}</p>"
                QToolTip.showText(event.globalPos(), text, self.viewport())
            else:
                QToolTip.hideText()
            return True
        return super().viewportEvent(event)

    def go_to(self, line: int, column: int) -> None:
        cursor = self.textCursor()
        cursor.setPosition(self.position_of(line, column))
        self.setTextCursor(cursor)
        self.centerCursor()

    def select_span(self, line: int, column: int, length: int) -> None:
        """Select `length` characters from ramen's line and column."""
        cursor = self.textCursor()
        cursor.setPosition(self.position_of(line, column))
        end = self.position_of(line, column + length)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        self.setTextCursor(cursor)
        self.centerCursor()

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
