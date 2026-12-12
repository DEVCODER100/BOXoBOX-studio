from PySide6.QtCore import QEvent, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QKeySequence, QShortcut, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLineEdit, QPlainTextEdit, QVBoxLayout

from .. import theme
from ..widgets import button, label

# Limits, so a program that prints without end cannot freeze the window.
MAX_LINES = 5000
MAX_CHARS = 500_000  # waiting to be shown
MAX_LINE = 2000  # longer lines are cut into pieces
FLUSH_MS = 50


def wrap(text: str, used: int) -> str:
    """Cut lines longer than MAX_LINE; the first line already has `used` characters."""
    lines = text.split("\n")
    for index, line in enumerate(lines):
        room = max(MAX_LINE - (used if index == 0 else 0), 0)
        if len(line) > room:
            rest = range(room, len(line), MAX_LINE)
            lines[index] = "\n".join([line[:room]] + [line[i:i + MAX_LINE] for i in rest])
    return "\n".join(lines)


class OutputPanel(QFrame):
    """Shows the output of runs and takes the input of the running program."""

    sent = Signal(str)  # a line for the program
    end_input = Signal()
    link_clicked = Signal(object)  # the Problem of a "line N"

    def __init__(self):
        super().__init__()
        self.setProperty("panel", True)
        self.setMinimumHeight(theme.OUTPUT_MIN)
        layout = QVBoxLayout(self)
        x = theme.OUTPUT_PADDING_X + 1
        y = theme.OUTPUT_PADDING_Y + 1
        layout.setContentsMargins(x, y + 2, x, y)
        layout.setSpacing(4)

        header = QHBoxLayout()
        header.addWidget(label("Terminal", tone="muted", size="small", strong=True))
        header.addStretch()
        self.clear_button = button("Clear", "quiet")
        self.clear_button.clicked.connect(self.clear)
        header.addWidget(self.clear_button)
        layout.addLayout(header)

        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setUndoRedoEnabled(False)
        self.text.setMaximumBlockCount(MAX_LINES)
        self.text.setAccessibleName("Output")
        self.text.setPlaceholderText("The output of your runs appears here.")
        self.text.document().setDocumentMargin(0)
        self.text.viewport().setMouseTracking(True)
        self.text.viewport().installEventFilter(self)
        layout.addWidget(self.text, 1)
        self.links: list = []  # what the n-th link goes to

        self.input_row = QFrame()
        row = QHBoxLayout(self.input_row)
        row.setContentsMargins(0, 0, 0, 0)
        self.input = QLineEdit()
        self.input.setAccessibleName("Program input")
        self.input.setPlaceholderText("Input for the program. Enter sends it, Ctrl+D ends it.")
        self.input.returnPressed.connect(self._send)
        row.addWidget(self.input, 1)
        self.end_button = button("End input", "quiet")
        self.end_button.clicked.connect(self._end_input)
        row.addWidget(self.end_button)
        end = QShortcut(QKeySequence("Ctrl+D"), self.input, context=Qt.ShortcutContext.WidgetShortcut)
        end.activated.connect(self._end_input)
        self.input_row.hide()  # only while a program runs
        layout.addWidget(self.input_row)

        self._pending: list[str] = []
        self._size = 0
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(FLUSH_MS)
        self.timer.timeout.connect(self.flush)

    def set_running(self, running: bool) -> None:
        self.input_row.setVisible(running)
        self.input.clear()
        self.input.setEnabled(True)
        self.end_button.setEnabled(True)

    # Writing

    def write(self, text: str) -> None:
        """Program output. It is shown a moment later, many pieces at once."""
        self._pending.append(text)
        self._size += len(text)
        if self._size > 2 * MAX_CHARS:
            self._pending = ["".join(self._pending)[-MAX_CHARS:]]
            self._size = MAX_CHARS
        if not self.timer.isActive():
            self.timer.start()

    def flush(self) -> None:
        self.timer.stop()
        if not self._pending:
            return
        text = "".join(self._pending)[-MAX_CHARS:].replace("\r\n", "\n")
        self._pending, self._size = [], 0
        parts = text.rsplit("\n", MAX_LINES)
        if len(parts) > MAX_LINES:  # everything now shown would scroll out anyway
            self.text.clear()
            text = "\n".join(parts[1:])
        self._insert(wrap(text, len(self.text.document().lastBlock().text())))

    def message(self, text: str, color: str = theme.MUTED, link=None, linked: str = "") -> None:
        """A line of the app's own, in its own color, after the program's output.

        With `link`, the part `linked` of the text can be clicked.
        """
        self.flush()
        start = "\n" if self.text.document().lastBlock().text() else ""
        before, found, after = text.partition(linked) if link and linked else (text, "", "")
        self._insert(start + before, color)
        if found:
            self.links.append(link)
            self._insert(found, color, anchor=str(len(self.links) - 1))
        self._insert(after + "\n", color)

    def echo(self, text: str) -> None:
        """What the user typed, right after the program's prompt."""
        self.flush()
        self._insert(f"{text}\n", theme.BLUE)

    def _insert(self, text: str, color: str = theme.TEXT, anchor: str = "") -> None:
        bar = self.text.verticalScrollBar()
        at_end = bar.value() >= bar.maximum() - 2
        style = QTextCharFormat()
        style.setForeground(QColor(color))
        if anchor:
            style.setAnchor(True)
            style.setAnchorHref(anchor)
            style.setFontUnderline(True)
        cursor = QTextCursor(self.text.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(text, style)
        if at_end:  # follow the output, unless the user scrolled up to read
            bar.setValue(bar.maximum())

    def clear(self) -> None:
        self.timer.stop()
        self._pending, self._size = [], 0
        self.text.clear()
        self.links = []

    # Links

    def eventFilter(self, watched, event):
        kind = event.type()
        if kind in (QEvent.Type.MouseMove, QEvent.Type.MouseButtonRelease):
            anchor = self.text.anchorAt(event.position().toPoint())
            if kind == QEvent.Type.MouseMove:
                shape = Qt.CursorShape.PointingHandCursor if anchor else Qt.CursorShape.IBeamCursor
                watched.setCursor(shape)
            elif (
                anchor
                and event.button() == Qt.MouseButton.LeftButton
                and not self.text.textCursor().hasSelection()
            ):
                self.link_clicked.emit(self.links[int(anchor)])
        return super().eventFilter(watched, event)

    # Input

    def _send(self) -> None:
        line = self.input.text()
        self.input.clear()
        self.echo(line)
        self.sent.emit(line + "\n")

    def _end_input(self) -> None:
        self.input.clear()
        self.input.setEnabled(False)
        self.end_button.setEnabled(False)
        self.end_input.emit()
