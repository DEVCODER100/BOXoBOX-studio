from PySide6.QtWidgets import QFrame, QVBoxLayout

from .. import theme
from ..widgets import label

# view id: (title, text while there is nothing to show)
VIEWS = {
    "explorer": ("Explorer", "No folder open"),
    "search": ("Search", "Search comes in Part 7"),
}


class Sidebar(QFrame):
    def __init__(self):
        super().__init__()
        self.setProperty("panel", True)
        self.setMinimumWidth(theme.SIDEBAR_MIN)
        layout = QVBoxLayout(self)
        pad = theme.SIDEBAR_PADDING
        layout.setContentsMargins(pad + 1, pad + 1, pad + 1, pad + 1)
        layout.setSpacing(14)
        self.title = label("", size="small", strong=True)
        self.message = label("", tone="muted", size="small")
        self.message.setWordWrap(True)
        layout.addWidget(self.title)
        layout.addWidget(self.message)
        layout.addStretch()
        self.view = ""
        self.show_view("explorer")

    def show_view(self, view: str) -> None:
        self.view = view
        title, message = VIEWS[view]
        self.title.setText(title)
        self.message.setText(message)
