"""The Search view of the sidebar."""

from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from .. import search, theme
from ..widgets import button, label

WAIT_MS = 300  # after the last key
SLICE_MS = 20  # of searching before the window gets its turn again


class SearchPanel(QWidget):
    activated = Signal(object)  # a search.Match

    def __init__(self):
        super().__init__()
        self.folder: Path | None = None
        self.unsaved = dict  # gives {path: text} of the files being edited
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        row = QHBoxLayout()
        row.setSpacing(4)
        self.input = QLineEdit()
        self.input.setAccessibleName("Search in files")
        self.input.setPlaceholderText("Search in files")
        self.input.textChanged.connect(self._changed)
        self.input.returnPressed.connect(self.start)
        row.addWidget(self.input, 1)
        self.match_case = button("Aa", "quiet")
        self.match_case.setCheckable(True)
        self.match_case.setToolTip("Match case")
        self.match_case.setAccessibleName("Match case")
        self.match_case.toggled.connect(self.start)
        row.addWidget(self.match_case)
        layout.addLayout(row)

        self.summary = label("", tone="muted", size="small")
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)

        self.tree = QTreeWidget()
        self.tree.setObjectName("explorer")  # the same look
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(10)
        self.tree.setRootIsDecorated(False)
        self.tree.setAccessibleName("Search results")
        self.tree.itemClicked.connect(self._activate)
        for key in ("Return", "Enter"):
            shortcut = QShortcut(QKeySequence(key), self.tree)
            shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
            shortcut.activated.connect(lambda: self._activate(self.tree.currentItem()))
        layout.addWidget(self.tree, 1)

        self.wait = QTimer(self)
        self.wait.setSingleShot(True)
        self.wait.setInterval(WAIT_MS)
        self.wait.timeout.connect(self.start)
        self.step = QTimer(self)  # runs while a search goes on
        self.step.timeout.connect(self._search_some)
        self._files = None
        self.matches = 0
        self.files = 0
        self._show_folder_state()

    def busy(self) -> bool:
        return self.wait.isActive() or self.step.isActive()

    def set_folder(self, folder: Path) -> None:
        self.folder = folder
        self.start()

    def _show_folder_state(self) -> None:
        self.summary.setText("" if self.folder else "Open a folder to search it")

    def _changed(self) -> None:
        self._stop()
        self.wait.start()

    def _stop(self) -> None:
        self.wait.stop()
        self.step.stop()
        self._files = None

    def start(self) -> None:
        self._stop()
        self.tree.clear()
        self.matches = self.files = 0
        query = self.input.text()
        if not query or not self.folder:
            self._show_folder_state()
            return
        pattern = search.pattern_for(query, self.match_case.isChecked())
        self._files = search.walk(self.folder, pattern, self.unsaved())
        self.summary.setText("Searching…")
        self.step.start()

    def _search_some(self) -> None:
        clock = QElapsedTimer()
        clock.start()
        while clock.elapsed() < SLICE_MS:
            found = next(self._files, None)
            if found is None:
                self._finish()
                return
            if found:
                self._add(found[: search.MAX_MATCHES - self.matches])
                if self.matches >= search.MAX_MATCHES:
                    self._finish(cut=True)
                    return

    def _finish(self, cut: bool = False) -> None:
        self._stop()
        if cut:
            text = f"The first {self.matches} matching lines. There may be more."
        elif self.matches:
            lines = "line" if self.matches == 1 else "lines"
            files = "file" if self.files == 1 else "files"
            text = f"{self.matches} {lines} in {self.files} {files}"
        else:
            text = "Nothing found"
        self.summary.setText(text)

    def _add(self, found: list) -> None:
        self.files += 1
        self.matches += len(found)
        path = found[0].path
        top = QTreeWidgetItem([str(path.relative_to(self.folder))])
        top.setToolTip(0, str(path))
        for match in found:
            child = QTreeWidgetItem([f"{match.line}: {match.snippet}"])
            child.setForeground(0, QColor(theme.MUTED))
            child.setData(0, Qt.ItemDataRole.UserRole, match)
            top.addChild(child)
        self.tree.addTopLevelItem(top)
        top.setExpanded(True)

    def _activate(self, item: QTreeWidgetItem | None) -> None:
        if item is None:
            return
        if match := item.data(0, Qt.ItemDataRole.UserRole):
            self.activated.emit(match)
        else:
            item.setExpanded(not item.isExpanded())
