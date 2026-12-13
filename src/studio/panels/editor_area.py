from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QStackedWidget, QTabBar, QVBoxLayout, QWidget

from .. import theme
from ..editor.code_editor import CodeEditor
from ..editor.find_bar import FindBar
from ..widgets import button, label
from .setup_page import SetupPage


class EditorArea(QFrame):
    """The tab strip and, under it, the editor of the chosen tab."""

    current_changed = Signal()  # another tab, or another name for this one
    close_requested = Signal(object)  # an editor
    opened = Signal(object)  # a new editor

    def __init__(self):
        super().__init__()
        self.setProperty("panel", True)
        self.setMinimumSize(theme.EDITOR_MIN_WIDTH, theme.EDITOR_MIN_HEIGHT)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self._editors: list[CodeEditor] = []
        self._untitled = 0
        self.text_size, self.line_gap = theme.TEXT_SIZE, theme.LINE_GAP
        layout = QVBoxLayout(self)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)

        self.tab_strip = QFrame()
        self.tab_strip.setObjectName("tabStrip")
        self.tab_strip.setFixedHeight(theme.TAB_STRIP_HEIGHT)
        row = QHBoxLayout(self.tab_strip)
        row.setContentsMargins(10, 8, 10, 0)
        self.tabs = QTabBar()
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.tabs.currentChanged.connect(self._show_current)
        row.addWidget(self.tabs, 0, Qt.AlignmentFlag.AlignBottom)
        row.addStretch()
        layout.addWidget(self.tab_strip)

        self.find_bar = FindBar(self.current)
        layout.addWidget(self.find_bar)

        self.ramen_missing = False
        self.setup_banner = self._setup_banner()
        layout.addWidget(self.setup_banner)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._empty_page())
        self.setup_page = SetupPage()
        self.stack.addWidget(self.setup_page)
        layout.addWidget(self.stack, 1)
        self.tabs.tabBarClicked.connect(self._leave_setup)

    def _empty_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addStretch()
        for text in ("No file open", "Open a file with Ctrl+O"):
            layout.addWidget(label(text, tone="muted"), 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()
        return page

    def _setup_banner(self) -> QWidget:
        """Above an open file, while ramen is missing."""
        banner = QFrame()
        row = QHBoxLayout(banner)
        row.setContentsMargins(14, 6, 14, 6)
        row.addWidget(label("RAMEN is not set up: Run, Check and Build need it.", tone="muted",
                            size="small"))
        row.addStretch()
        self.setup_button = button("Set up RAMEN", "outline")
        self.setup_button.clicked.connect(self.show_setup)
        row.addWidget(self.setup_button)
        banner.hide()
        return banner

    def set_ramen_missing(self, problem: str | None) -> None:
        """`problem` says why ramen cannot be used; None: it can."""
        showing = self.stack.currentWidget() is self.setup_page
        self.ramen_missing = problem is not None
        self.setup_page.problem.setText(problem or "")
        self._show_current()
        if showing and self.ramen_missing:
            self.show_setup()

    def show_setup(self) -> None:
        self.find_bar.hide()
        self.setup_banner.hide()
        self.stack.setCurrentWidget(self.setup_page)

    def _leave_setup(self, index: int) -> None:
        """A click on the tab that is already chosen goes back to its file."""
        if index >= 0 and self.stack.currentWidget() is self.setup_page:
            self._show_current()

    def editors(self) -> list[CodeEditor]:
        return list(self._editors)

    def current(self) -> CodeEditor | None:
        index = self.tabs.currentIndex()
        return self._editors[index] if 0 <= index < len(self._editors) else None

    def find_path(self, path: Path) -> CodeEditor | None:
        wanted = path.resolve()
        return next((e for e in self._editors if e.path and e.path.resolve() == wanted), None)

    def name_of(self, editor: CodeEditor) -> str:
        return editor.path.name if editor.path else editor.untitled

    def new_file(self) -> CodeEditor:
        self._untitled += 1
        editor = CodeEditor()
        editor.untitled = f"Untitled {self._untitled}"
        return self._add(editor)

    def open_file(self, path: Path) -> CodeEditor:
        """Show the file, in its own tab if it has one. Raises files.FileError."""
        editor = self.find_path(path)
        if editor is None:
            return self._add(CodeEditor(path.absolute()))
        self.show_editor(editor)
        return editor

    def open_view(self, key: tuple, title: str, language: str, text: str) -> CodeEditor:
        """Show text in a read-only tab. The same key uses the same tab again."""
        editor = next((e for e in self._editors if e.view == key), None)
        if editor is None:
            editor = CodeEditor()
            editor.view, editor.view_language, editor.untitled = key, language, title
            editor.show_text(text)
            return self._add(editor)
        editor.show_text(text)
        self.show_editor(editor)
        return editor

    def set_text_size(self, size: int, line_gap: int) -> None:
        self.text_size, self.line_gap = size, line_gap
        for editor in self._editors:
            editor.set_text_size(size, line_gap)

    def _add(self, editor: CodeEditor) -> CodeEditor:
        editor.set_text_size(self.text_size, self.line_gap)
        self._editors.append(editor)
        self.stack.addWidget(editor)
        index = self.tabs.addTab("")
        close = button("×", "tabClose")
        close.setAccessibleName("Close tab")
        close.setToolTip("Close (Ctrl+W)")
        close.clicked.connect(lambda _=False, e=editor: self.close_requested.emit(e))
        self.tabs.setTabButton(index, QTabBar.ButtonPosition.RightSide, close)
        editor.document().modificationChanged.connect(lambda _=False, e=editor: self.retitle(e))
        self.retitle(editor)
        self.opened.emit(editor)
        self.show_editor(editor)
        return editor

    def show_editor(self, editor: CodeEditor) -> None:
        self.tabs.setCurrentIndex(self._editors.index(editor))
        self._show_current()
        editor.setFocus()

    def retitle(self, editor: CodeEditor) -> None:
        if editor not in self._editors:
            return
        index = self._editors.index(editor)
        dot = "• " if editor.is_modified() else ""
        self.tabs.setTabText(index, dot + self.name_of(editor).replace("&", "&&"))
        self.tabs.setTabToolTip(index, 
            str(editor.path or ("A read-only view" if editor.view else "Not saved yet")))

    def remove(self, editor: CodeEditor) -> None:
        index = self._editors.index(editor)
        editor.timer.stop()
        del self._editors[index]  # first: removeTab picks the next tab
        self.stack.removeWidget(editor)
        self.tabs.removeTab(index)
        editor.deleteLater()
        self._show_current()

    def _show_current(self, _index: int = 0) -> None:
        editor = self.current()
        self.setup_banner.setVisible(self.ramen_missing and editor is not None)
        if editor is None:
            self.find_bar.hide()
            self.stack.setCurrentIndex(0)
            if self.ramen_missing:
                self.stack.setCurrentWidget(self.setup_page)
        else:
            self.stack.setCurrentWidget(editor)
            self.find_bar.count.setText("")
        self.current_changed.emit()
