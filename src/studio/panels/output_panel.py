from PySide6.QtWidgets import QFrame, QPlainTextEdit, QVBoxLayout

from .. import theme
from ..widgets import label


class OutputPanel(QFrame):
    """Shows the output of runs. Running comes in Part 3."""

    def __init__(self):
        super().__init__()
        self.setProperty("panel", True)
        self.setMinimumHeight(theme.OUTPUT_MIN)
        layout = QVBoxLayout(self)
        x = theme.OUTPUT_PADDING_X + 1
        y = theme.OUTPUT_PADDING_Y + 1
        layout.setContentsMargins(x, y + 2, x, y)
        layout.setSpacing(4)
        layout.addWidget(label("Terminal", tone="muted", size="small", strong=True))
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setAccessibleName("Output")
        self.text.setPlaceholderText("The output of your runs appears here.")
        self.text.document().setDocumentMargin(0)
        layout.addWidget(self.text)

    def clear(self) -> None:
        self.text.clear()
