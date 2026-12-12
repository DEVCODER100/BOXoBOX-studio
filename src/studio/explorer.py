"""The tree of the opened folder, in the sidebar."""

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QModelIndex, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QFileSystemModel,
    QFrame,
    QHBoxLayout,
    QLabel,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme
from .widgets import label

ICON_SIZE = 14
LETTERS = {".md": theme.BLUE}  # other files get their first letter, muted


@lru_cache
def _letter_icon(letter: str, color: str) -> QIcon:
    picture = QPixmap(ICON_SIZE * 2, ICON_SIZE * 2)
    picture.setDevicePixelRatio(2.0)
    picture.fill(Qt.GlobalColor.transparent)
    painter = QPainter(picture)
    painter.setFont(theme.font(theme.SMALL_SIZE))
    painter.setPen(QColor(color))
    painter.drawText(0, 0, ICON_SIZE, ICON_SIZE, Qt.AlignmentFlag.AlignCenter, letter)
    painter.end()
    return icons.untinted(picture)


class FileModel(QFileSystemModel):
    """The files on disk, with the app's own icons."""

    def __init__(self, tree: QTreeView):
        super().__init__(tree)
        self.tree = tree

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if role != Qt.ItemDataRole.DecorationRole or index.column() != 0:
            return super().data(index, role)
        if self.isDir(index):
            name = "chevron_down" if self.tree.isExpanded(index) else "chevron_right"
            return icons.icon(name, theme.MUTED, ICON_SIZE)
        suffix = Path(self.fileName(index)).suffix.lower()
        if suffix == ".rmn":
            return icons.ramen_icon(ICON_SIZE)
        return _letter_icon(suffix[1:2].upper() or "·", LETTERS.get(suffix, theme.MUTED))


class Explorer(QWidget):
    file_activated = Signal(Path)

    def __init__(self):
        super().__init__()
        self.folder: Path | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        head = QFrame()
        row = QHBoxLayout(head)
        row.setContentsMargins(8, 0, 8, 0)
        row.setSpacing(8)
        chevron = QLabel()
        chevron.setPixmap(icons.pixmap("chevron_down", theme.MUTED, ICON_SIZE))
        self.name = label("")
        row.addWidget(chevron)
        row.addWidget(self.name, 1)
        layout.addWidget(head)

        self.tree = QTreeView()
        self.tree.setObjectName("explorer")
        self.tree.setHeaderHidden(True)
        self.tree.setRootIsDecorated(False)  # folders show their own chevron
        self.tree.setIndentation(14)
        self.tree.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        self.tree.setExpandsOnDoubleClick(False)
        self.tree.clicked.connect(self.activate)
        for key in ("Return", "Enter"):
            shortcut = QShortcut(QKeySequence(key), self.tree)
            shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
            shortcut.activated.connect(lambda: self.activate(self.tree.currentIndex()))
        self.model: FileModel | None = None
        layout.addWidget(self.tree, 1)

    def set_folder(self, folder: Path) -> None:
        self.folder = folder
        self.name.setText(folder.name or str(folder))
        self.name.setToolTip(str(folder))
        if self.model is None:  # made late: it starts a thread that watches files
            self.model = FileModel(self.tree)
            self.tree.setModel(self.model)
            for column in range(1, self.model.columnCount()):
                self.tree.hideColumn(column)
        self.tree.setRootIndex(self.model.setRootPath(str(folder)))

    def activate(self, index: QModelIndex) -> None:
        if not index.isValid():
            return
        if self.model.isDir(index):
            self.tree.setExpanded(index, not self.tree.isExpanded(index))
        else:
            self.file_activated.emit(Path(self.model.filePath(index)))

    def set_current(self, path: Path | None) -> None:
        """Highlight the file of the current tab, if it is in this folder."""
        if self.model is None:
            return
        if path is not None and path.is_relative_to(self.folder) and path.exists():
            self.tree.setCurrentIndex(self.model.index(str(path)))
        else:
            self.tree.setCurrentIndex(QModelIndex())
            self.tree.clearSelection()
