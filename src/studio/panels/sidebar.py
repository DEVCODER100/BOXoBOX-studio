from PySide6.QtWidgets import QFrame, QVBoxLayout

from pathlib import Path

from .. import theme
from ..explorer import Explorer
from .search_panel import SearchPanel
from ..widgets import label

# view id: (title, text while there is nothing to show)
VIEWS = {
    "explorer": ("Explorer", "No folder open"),
    "search": ("Search", ""),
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
        self.explorer = Explorer()
        layout.addWidget(self.explorer, 1)
        self.search = SearchPanel()
        layout.addWidget(self.search, 1)
        layout.addStretch()
        self.view = ""
        self.show_view("explorer")

    def show_view(self, view: str) -> None:
        self.view = view
        title, message = VIEWS[view]
        self.title.setText(title)
        if view == "search":  # which folder is searched
            folder = self.explorer.folder
            message = f"In all files of {folder.name}" if folder else "Open a folder to search it"
        self.message.setText(message)
        tree = view == "explorer" and self.explorer.folder is not None
        self.explorer.setVisible(tree)
        self.search.setVisible(view == "search")
        self.message.setVisible(not tree)

    def set_folder(self, folder: Path) -> None:
        self.explorer.set_folder(folder)
        self.search.set_folder(folder)
        self.show_view(self.view)
