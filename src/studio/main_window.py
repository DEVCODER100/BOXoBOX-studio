"""The layout of the window, and what shows and hides which panel."""

from pathlib import Path

from PySide6.QtCore import QSettings, QSize, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenuBar,
    QMessageBox,
    QPlainTextEdit,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from . import __version__, files, icons, menus, theme
from .about import AboutBox, ToolPathsDialog
from .building import BuildControl
from .extras import ExtraControl
from .formatting import Formatter
from .insight import InsightControl
from .panels.activity_bar import ActivityBar
from .panels.editor_area import EditorArea
from .panels.output_panel import OutputPanel
from .panels.right_panel import RightPanel
from .panels.sidebar import Sidebar
from .panels.status_bar import StatusBar
from .panels.status_line import StatusLine
from .problems import ProblemControl
from .running import RunControl
from .tools.config import REPOS, Tools
from .versions import Versions
from .views import ViewControl
from .widgets import button

FILTERS = "RAMEN files (*.rmn);;All files (*)"


class MainWindow(QMainWindow):
    def __init__(self, settings: QSettings | None = None):
        """With `settings`, the folder, tabs and auto save choice are remembered."""
        super().__init__()
        self.settings = settings
        self.tools = Tools(settings)
        self.versions = Versions(self.tools, self)
        self.folder: Path | None = None
        self._restoring = False
        self.setWindowTitle("BOXoBOX Studio")
        self.setWindowIcon(icons.app_icon())
        self.setMinimumSize(theme.WINDOW_MIN_WIDTH, theme.WINDOW_MIN_HEIGHT)
        self._sizes_set = False

        self.activity_bar = ActivityBar()
        self.sidebar = Sidebar()
        self.editor_area = EditorArea()
        self.status_line = StatusLine()
        self.output_panel = OutputPanel()
        self.right_panel = RightPanel()
        self.status_bar = StatusBar()

        root = QWidget()
        root.setObjectName("root")
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._top_bar())
        layout.addWidget(self._body(), 1)
        layout.addWidget(self.status_bar)
        self.setCentralWidget(root)

        self.memory_limit = settings.value("build/memoryLimit", 0, int) if settings else 0  # MB
        self.run_control = RunControl(self)
        self.views = ViewControl(self)
        self.extras = ExtraControl(self)
        self.formatter = Formatter(self)
        self.build = BuildControl(self)  # before the files: it follows the tabs
        self._connect()
        self._connect_files()
        self._connect_settings()
        self.problems = ProblemControl(self)  # after the files: it follows the tabs
        self.insight = InsightControl(self)
        self.versions.finished.connect(self._warn_about_versions)
        self.editor_area.setup_page.check_again.connect(self.check_ramen_again)
        self.editor_area.setup_page.tool_paths.connect(self.edit_tool_paths)
        self._update_activity()

    # Layout

    def _top_bar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("topBar")
        bar.setFixedHeight(theme.TOP_BAR_HEIGHT)
        row = QHBoxLayout(bar)
        row.setContentsMargins(14, 0, 14, 0)
        row.setSpacing(6)

        logo = QLabel()
        logo.setPixmap(icons.logo_pixmap(30))
        logo.setAccessibleName("BOXoBOX logo")
        row.addWidget(logo)
        row.addSpacing(4)

        self.menu_bar = QMenuBar()
        self.menu_bar.setNativeMenuBar(False)
        self.menu_bar.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self.actions_by_id = menus.build_menus(self.menu_bar)
        for action in self.actions_by_id.values():
            self.addAction(action)  # shortcuts work anywhere in the window
        row.addWidget(self.menu_bar, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addStretch()

        self.files_button = button("Files", "quiet")
        self.terminal_button = button("Terminal", "quiet")
        self.deck_button = button("Deck", "quiet")
        self.stop_button = button("Stop", "outline")
        self.stop_button.setIcon(icons.icon("stop", theme.MUTED, 10))
        self.stop_button.setFixedSize(68, 26)
        self.stop_button.setEnabled(False)  # until something runs
        self.run_button = button("Run", "run")
        self.run_button.setIcon(icons.icon("play", theme.BACKGROUND, 10))
        self.run_button.setIconSize(QSize(10, 10))
        self.run_button.setFixedSize(70, 26)
        for item in (self.files_button, self.terminal_button, self.deck_button,
                     self.stop_button, self.run_button):
            row.addWidget(item)
        return bar

    def _body(self) -> QWidget:
        body = QWidget()
        row = QHBoxLayout(body)
        row.setContentsMargins(theme.GAP, 0, theme.GAP, theme.GAP)
        row.setSpacing(theme.GAP)
        row.addWidget(self.activity_bar)

        above = QWidget()
        above_layout = QVBoxLayout(above)
        above_layout.setContentsMargins(0, 0, 0, 0)
        above_layout.setSpacing(theme.GAP)
        above_layout.addWidget(self.editor_area, 1)
        above_layout.addWidget(self.status_line)

        self.center_splitter = self._splitter(Qt.Orientation.Vertical, (above, self.output_panel), 0)
        self.main_splitter = self._splitter(
            Qt.Orientation.Horizontal,
            (self.sidebar, self.center_splitter, self.right_panel),
            1,
        )
        row.addWidget(self.main_splitter, 1)
        return body

    def _splitter(self, orientation, widgets, stretched: int) -> QSplitter:
        """A splitter where only `widgets[stretched]` grows with the window."""
        result = QSplitter(orientation)
        result.setHandleWidth(theme.GAP)
        result.setChildrenCollapsible(False)
        for index, widget in enumerate(widgets):
            result.addWidget(widget)
            result.setStretchFactor(index, 1 if index == stretched else 0)
        return result

    def showEvent(self, event):
        super().showEvent(event)
        if not self._sizes_set:
            self._sizes_set = True
            self.apply_default_sizes()
            (self.editor_area.current() or self.editor_area).setFocus()

    def apply_default_sizes(self) -> None:
        self.layout().activate()
        self.centralWidget().layout().activate()
        width = self.main_splitter.width() - 2 * theme.GAP
        middle = width - theme.SIDEBAR_OUTER - theme.RIGHT_PANEL_WIDTH
        self.main_splitter.setSizes([theme.SIDEBAR_OUTER, middle, theme.RIGHT_PANEL_WIDTH])
        height = self.center_splitter.height() - theme.GAP
        self.center_splitter.setSizes([height - theme.OUTPUT_OUTER, theme.OUTPUT_OUTER])

    # Behaviour

    def _connect(self) -> None:
        act = self.actions_by_id
        handlers = {
            "view.explorer": lambda: self.show_view("explorer"),
            "view.search": self.show_search,
            "view.ir": self.views.ir_view,
            "view.c": self.views.c_view,
            "edit.format": self.formatter.format_file,
            "run.tests": self.extras.run_tests,
            "terminal.prompt": self.extras.prompt,
            "view.sidebar": lambda: self.toggle(self.sidebar),
            "view.terminal": lambda: self.toggle(self.output_panel),
            "view.deck": lambda: self.toggle(self.right_panel),
            "terminal.new": lambda: self.set_panel(self.output_panel, True),
            "terminal.clear": self.output_panel.clear,
            "terminal.run_current": self.run_control.run,
            "run.file": self.run_control.run,
            "run.check": lambda: self.problems.check_now(),
            "run.build": self.build.build,
            "run.build_run": lambda: self.build.build(then_run=True),
            "run.memory": self.choose_memory_limit,
            "more.about": self.show_about,
        }
        for action_id, handler in handlers.items():
            act[action_id].triggered.connect(lambda _=False, h=handler: h())
        act["file.auto_save"].toggled.connect(self.status_bar.set_auto_save)

        self.files_button.clicked.connect(act["view.sidebar"].trigger)
        self.terminal_button.clicked.connect(act["view.terminal"].trigger)
        self.deck_button.clicked.connect(act["view.deck"].trigger)
        self.run_button.clicked.connect(act["run.file"].trigger)
        self.activity_bar.clicked.connect(self._activity_clicked)
        self.sidebar.search.unsaved = self._unsaved_texts
        self.sidebar.search.activated.connect(self.open_match)

    def _activity_clicked(self, key: str) -> None:
        if key == "run":
            self.actions_by_id["run.file"].trigger()
        elif self.sidebar.view == key and not self.sidebar.isHidden():
            self.set_panel(self.sidebar, False)
        else:
            self.show_search() if key == "search" else self.show_view(key)

    def show_search(self) -> None:
        """Ctrl+Shift+F: the Search view, ready to type in."""
        editor = self.editor_area.current()
        selected = editor.textCursor().selectedText() if editor else ""
        self.show_view("search")
        box = self.sidebar.search.input
        if selected and "\u2029" not in selected:
            box.setText(selected)
        box.setFocus()
        box.selectAll()

    def _unsaved_texts(self) -> dict[Path, str]:
        return {
            e.path.resolve(): e.text()
            for e in self.editor_area.editors()
            if e.path and e.is_modified()
        }

    def open_match(self, match) -> None:
        if not self.open_path(match.path):
            return
        editor = self.editor_area.current()
        if match.line <= editor.blockCount():
            editor.select_span(match.line, match.column, match.length)
        editor.setFocus()

    def show_view(self, view: str) -> None:
        self.sidebar.show_view(view)
        self.set_panel(self.sidebar, True)

    def toggle(self, widget: QWidget) -> None:
        self.set_panel(widget, widget.isHidden())

    def set_panel(self, widget: QWidget, visible: bool) -> None:
        widget.setVisible(visible)
        self._update_activity()

    def _update_activity(self) -> None:
        self.activity_bar.set_active(None if self.sidebar.isHidden() else self.sidebar.view)

    def choose_memory_limit(self) -> None:
        """For `boxobox build --memory-limit`. 0 leaves the tool's own limit."""
        self.memory_dialog = box = QInputDialog(self)
        box.setWindowTitle("Memory limit")
        box.setLabelText("Memory limit of built programs, in MB:")
        box.setInputMode(QInputDialog.InputMode.IntInput)
        box.setIntRange(0, 1_000_000)
        box.setIntValue(self.memory_limit)
        box.findChild(QSpinBox).setSpecialValueText("Default (1 GB)")
        box.intValueSelected.connect(self.set_memory_limit)
        box.open()

    def set_memory_limit(self, megabytes: int) -> None:
        self.memory_limit = megabytes
        if self.settings:
            self.settings.setValue("build/memoryLimit", megabytes)

    def _connect_settings(self) -> None:
        deck = self.right_panel
        if self.settings:
            deck.use_settings(self.settings)

        def apply(_value: int = 0) -> None:
            self.editor_area.set_text_size(deck.text_size.value, deck.line_gap.value)

        deck.text_size.changed.connect(apply)
        deck.line_gap.changed.connect(apply)
        apply()

    # Editing

    def _connect_files(self) -> None:
        act = self.actions_by_id
        area = self.editor_area
        handlers = {
            "file.new": area.new_file,
            "file.open_file": self.choose_file,
            "file.open_folder": self.choose_folder,
            "file.save": self.save_current,
            "file.save_as": self.save_current_as,
            "edit.undo": lambda: self._edit("undo"),
            "edit.redo": lambda: self._edit("redo"),
            "edit.cut": lambda: self._edit("cut"),
            "edit.copy": lambda: self._edit("copy"),
            "edit.paste": lambda: self._edit("paste"),
            "selection.all": lambda: self._edit("selectAll"),
            "selection.line": self.select_line,
            "go.line": self.choose_line,
            "edit.find": lambda: area.find_bar.open(replace=False),
            "edit.replace": lambda: area.find_bar.open(replace=True),
        }
        for action_id, handler in handlers.items():
            act[action_id].triggered.connect(lambda _=False, h=handler: h())
        act["file.auto_save"].toggled.connect(self._auto_save_toggled)
        area.opened.connect(
            lambda editor: editor.idle.connect(lambda e=editor: self.auto_save(e))
        )
        area.current_changed.connect(self._current_changed)
        area.close_requested.connect(self.close_editor)
        self.sidebar.explorer.file_activated.connect(self.open_path)
        close = QShortcut(QKeySequence("Ctrl+W"), self)
        close.activated.connect(self.close_current)

    def _current_changed(self) -> None:
        editor = self.editor_area.current()
        ramen = editor is None or editor.highlighter.document() is not None
        language = editor.view_language if editor else ""
        self.status_bar.language.setText(language or ("RAMEN" if ramen else "Text"))
        self.sidebar.explorer.set_current(editor.path if editor else None)
        self.save_session()

    def _edit(self, method: str) -> None:
        widget = QApplication.focusWidget()
        if not isinstance(widget, (QPlainTextEdit, QLineEdit)):
            widget = self.editor_area.current()
        if widget is not None:
            getattr(widget, method)()

    def select_line(self) -> None:
        if editor := self.editor_area.current():
            editor.select_line()

    def choose_line(self) -> None:
        editor = self.editor_area.current()
        if editor is None:
            return
        self.line_dialog = box = QInputDialog(self)
        box.setWindowTitle("Go to line")
        box.setLabelText(f"Line (1 to {editor.blockCount()}):")
        box.setInputMode(QInputDialog.InputMode.IntInput)
        box.setIntRange(1, editor.blockCount())
        box.setIntValue(editor.textCursor().blockNumber() + 1)
        box.intValueSelected.connect(editor.go_to_line)
        box.finished.connect(lambda _: editor.setFocus())
        box.open()

    # Files

    def _file_dialog(self, title: str, mode: QFileDialog.FileMode, chosen) -> None:
        """A dialog that does not stop the program while it is open."""
        self.file_dialog = box = QFileDialog(self, title, str(self._start_folder()))
        box.setFileMode(mode)
        if mode == QFileDialog.FileMode.Directory:
            box.setOption(QFileDialog.Option.ShowDirsOnly)
        else:
            box.setNameFilter(FILTERS)
        box.filesSelected.connect(lambda paths: [chosen(Path(p)) for p in paths])
        box.open()

    def _start_folder(self) -> Path:
        editor = self.editor_area.current()
        if editor and editor.path:
            return editor.path.parent
        return self.folder or Path.home()

    def choose_file(self) -> None:
        self._file_dialog("Open file", QFileDialog.FileMode.ExistingFiles, self.open_path)

    def choose_folder(self) -> None:
        self._file_dialog("Open folder", QFileDialog.FileMode.Directory, self.open_folder)

    def may_open(self, path: Path) -> bool:
        """A very large file is opened only if the user says so: it takes long."""
        if self.editor_area.find_path(path):
            return True
        try:
            size = path.stat().st_size
        except OSError:
            return True  # opening it says what is wrong
        return size <= files.LARGE_BYTES or self.confirm_large(path, size)

    def open_path(self, path: Path) -> bool:
        if not self.may_open(path):
            return False
        try:
            self.editor_area.open_file(path)
        except files.FileError as error:
            self.show_error(str(error))
            return False
        return True

    def open_folder(self, path: Path) -> None:
        self.folder = path.absolute()
        self.sidebar.set_folder(self.folder)
        self.show_view("explorer")
        self._current_changed()
        self.save_session()

    def save_current(self) -> None:
        if editor := self.editor_area.current():
            self.save_editor(editor)

    def save_current_as(self) -> None:
        if editor := self.editor_area.current():
            self.save_as(editor)

    def file_editor(self):
        """The current editor, unless there is none or it is a read-only view."""
        editor = self.editor_area.current()
        if editor is not None and editor.view:
            self.status_bar.set_note("This is a read-only view. Choose a file's tab first.")
            return None
        return editor

    def ready_file(self, *tools: str):
        """The current .rmn file, saved and ready to give to a tool; or None, saying why."""
        if self.editor_area.current() is None:
            self.status_bar.set_note("Open a file first")
            return None
        editor = self.file_editor()
        if editor is None:
            return None
        if self.run_control.runner.is_running():
            self.status_bar.set_note("A program is already running. Press Stop first.")
            return None
        for tool in tools:
            if problem := self.tools.problem(tool):
                self.show_error(problem)
                return None
        unsaved = editor.path is None or editor.is_modified() or not editor.path.is_file()
        if unsaved and not self.save_editor(editor):
            self.status_bar.set_note("The file was not saved")
            return None
        if editor.path.suffix != ".rmn":
            self.status_bar.set_note("This works on .rmn files only")
            return None
        if editor.changed_on_disk():
            self.status_bar.set_note("The file changed on disk. Save it first.")
            return None
        return editor

    def save_editor(self, editor) -> bool:
        if editor.view:
            self.status_bar.set_note("This is a read-only view")
            return False
        if editor.path is None:
            return self.save_as(editor)
        if editor.changed_on_disk() and not self.confirm_overwrite(editor.path):
            return False
        return self._write(editor, editor.path)

    def save_as(self, editor) -> bool:
        if editor.view:
            self.status_bar.set_note("This is a read-only view")
            return False
        path = self.ask_save_path(editor)
        if path is None:
            return False
        other = self.editor_area.find_path(path)
        if other is editor:
            other = None
        if other is not None and other.is_modified():
            self.show_error(f"{path.name} is open with unsaved changes. Save or close that tab first.")
            return False
        if not self._write(editor, path.absolute()):
            return False
        if other is not None:
            self.editor_area.remove(other)  # its file now holds this text
        return True

    def _write(self, editor, path: Path, quiet: bool = False) -> bool:
        try:
            editor.save(path)
        except files.FileError as error:
            self.status_bar.set_note(str(error))
            if not quiet:
                self.show_error(str(error))
            return False
        self.editor_area.retitle(editor)
        self.status_bar.set_note(f"Saved {path.name}")
        self._current_changed()
        return True

    def auto_save(self, editor) -> bool:
        """Save a file that has a name, unless something else changed it meanwhile."""
        if not self.actions_by_id["file.auto_save"].isChecked():
            return False
        if editor.path is None or not editor.is_modified():
            return False
        if editor.changed_on_disk():
            self.status_bar.set_note(
                f"Not auto saved: {editor.path.name} changed on disk. Ctrl+S overwrites it."
            )
            return False
        return self._write(editor, editor.path, quiet=True)

    def _auto_save_toggled(self, on: bool) -> None:
        if on:
            for editor in self.editor_area.editors():
                self.auto_save(editor)
        self.save_session()

    # Closing

    def may_close(self, editor) -> bool:
        """True when closing this tab cannot lose work the user wants."""
        # A file that was removed outside lives only in this tab now.
        gone = editor.path is not None and not editor.path.exists()
        if not gone and (not editor.is_modified() or self.auto_save(editor)):
            return True
        answer = self.ask_unsaved(self.editor_area.name_of(editor))
        if answer == "save":
            return self.save_editor(editor)
        return answer == "discard"

    def close_editor(self, editor) -> None:
        if self.may_close(editor):
            self.editor_area.remove(editor)

    def close_current(self) -> None:
        if editor := self.editor_area.current():
            self.close_editor(editor)

    def closeEvent(self, event):
        if not all(self.may_close(editor) for editor in self.editor_area.editors()):
            event.ignore()
            return
        self.save_session()
        self.run_control.runner.shutdown()
        self.problems.checker.shutdown()
        self.insight.inspector.shutdown()
        self.formatter.shutdown()
        self.versions.shutdown()
        event.accept()

    # Questions to the user (the tests answer these themselves)

    def ask_unsaved(self, name: str) -> str:
        buttons = QMessageBox.StandardButton
        answer = QMessageBox.question(
            self, "Unsaved changes", f"Save the changes to {name}?",
            buttons.Save | buttons.Discard | buttons.Cancel, buttons.Save,
        )
        return {buttons.Save: "save", buttons.Discard: "discard"}.get(answer, "cancel")

    def confirm_overwrite(self, path: Path) -> bool:
        buttons = QMessageBox.StandardButton
        answer = QMessageBox.question(
            self, "File changed on disk",
            f"{path.name} was changed or removed outside the editor. Overwrite it?",
            buttons.Yes | buttons.Cancel, buttons.Cancel,
        )
        return answer == buttons.Yes

    def confirm_large(self, path: Path, size: int) -> bool:
        buttons = QMessageBox.StandardButton
        answer = QMessageBox.question(
            self, "Large file",
            f"{path.name} is {size / 1_000_000:.1f} MB. Opening it can take long "
            "and use much memory. Open it?",
            buttons.Yes | buttons.Cancel, buttons.Cancel,
        )
        return answer == buttons.Yes

    def ask_save_path(self, editor) -> Path | None:
        box = QFileDialog(self, "Save as", str(self._start_folder()), FILTERS)
        box.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        box.setDefaultSuffix("rmn")
        if editor.path:
            box.selectFile(editor.path.name)
        if box.exec() and box.selectedFiles():
            return Path(box.selectedFiles()[0])
        return None

    def show_error(self, text: str) -> None:
        self.error_box = box = QMessageBox(
            QMessageBox.Icon.Warning, "BOXoBOX Studio", text, parent=self
        )
        box.open()

    # Remembered between starts

    def save_session(self) -> None:
        if self.settings is None or self._restoring:
            return
        current = self.editor_area.current()
        values = {
            "folder": str(self.folder or ""),
            "tabs": [str(e.path) for e in self.editor_area.editors() if e.path],
            "current": str(current.path) if current and current.path else "",
            "autoSave": self.actions_by_id["file.auto_save"].isChecked(),
        }
        for key, value in values.items():
            self.settings.setValue(key, value)

    def restore_session(self) -> None:
        if self.settings is None:
            return
        get = self.settings.value
        folder, current = get("folder", "", str), get("current", "", str)
        tabs = get("tabs", [], list)
        auto_save = get("autoSave", True, bool)
        self._restoring = True
        self.actions_by_id["file.auto_save"].setChecked(auto_save)
        if folder and Path(folder).is_dir():
            self.open_folder(Path(folder))
        missing = []
        for tab in tabs:
            if not self.may_open(Path(tab)):
                continue
            try:
                self.editor_area.open_file(Path(tab))
            except files.FileError:
                missing.append(Path(tab).name)
        if current and (editor := self.editor_area.find_path(Path(current))):
            self.editor_area.show_editor(editor)
        self._restoring = False
        if missing:
            self.status_bar.set_note(f"Could not reopen {', '.join(missing)}")

    def about_text(self) -> str:
        return f"BOXoBOX Studio {__version__}\nA code editor for RAMEN and BOXoBOX."

    def show_about(self) -> None:
        self.about_box = AboutBox(self)
        self.about_box.open()

    def edit_tool_paths(self) -> None:
        self.paths_dialog = ToolPathsDialog(self.tools, self)
        self.paths_dialog.accepted.connect(self.check_tools)
        self.paths_dialog.open()

    def check_tools(self) -> None:
        """Say when ramen or boxobox is missing, and compare their versions."""
        problems = {tool: self.tools.problem(tool) for tool in REPOS}
        if missing := [text for text in problems.values() if text]:
            self.status_bar.set_note(missing[0].splitlines()[0])
        self.editor_area.set_ramen_missing(problems["ramen"])
        if not problems["ramen"]:
            self.versions.start()

    def check_ramen_again(self) -> None:
        """The button of the setup screen."""
        self.check_tools()
        if self.editor_area.ramen_missing:
            self.status_bar.set_note("RAMEN was not found yet")
            return
        self.status_bar.set_note("RAMEN was found")
        if editor := self.editor_area.current():
            self.problems.check(editor, wait=0)
            self.insight.ask(editor, wait=0)

    def _warn_about_versions(self) -> None:
        if warning := self.versions.warning:
            self.status_bar.set_note(warning)
            self.output_panel.message(warning, theme.RED)
