"""The layout of the window, and what shows and hides which panel."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenuBar,
    QMessageBox,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from . import __version__, icons, menus, theme
from .panels.activity_bar import ActivityBar
from .panels.editor_area import EditorArea
from .panels.output_panel import OutputPanel
from .panels.right_panel import RightPanel
from .panels.sidebar import Sidebar
from .panels.status_bar import StatusBar
from .panels.status_line import StatusLine
from .widgets import button


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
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

        self._connect()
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
        self.stop_button.setEnabled(False)  # nothing runs until Part 3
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
            self.editor_area.setFocus()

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
            "view.search": lambda: self.show_view("search"),
            "view.sidebar": lambda: self.toggle(self.sidebar),
            "view.terminal": lambda: self.toggle(self.output_panel),
            "view.deck": lambda: self.toggle(self.right_panel),
            "terminal.new": lambda: self.set_panel(self.output_panel, True),
            "terminal.clear": self.output_panel.clear,
            "more.about": self.show_about,
        }
        for action_id, handler in handlers.items():
            act[action_id].triggered.connect(lambda _=False, h=handler: h())

        for _, items in menus.MENUS:
            for item in items:
                if item.part is not None:
                    act[item.id].triggered.connect(
                        lambda _=False, i=item: self.not_built_yet(i.id)
                    )
        act["file.auto_save"].toggled.connect(self.status_bar.set_auto_save)

        self.files_button.clicked.connect(act["view.sidebar"].trigger)
        self.terminal_button.clicked.connect(act["view.terminal"].trigger)
        self.deck_button.clicked.connect(act["view.deck"].trigger)
        self.run_button.clicked.connect(act["run.file"].trigger)
        self.activity_bar.clicked.connect(self._activity_clicked)

    def _activity_clicked(self, key: str) -> None:
        if key == "run":
            self.actions_by_id["run.file"].trigger()
        elif self.sidebar.view == key and not self.sidebar.isHidden():
            self.set_panel(self.sidebar, False)
        else:
            self.show_view(key)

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

    def not_built_yet(self, action_id: str) -> None:
        item = menus.item(action_id)
        self.status_bar.set_note(f"{item.text.rstrip('…')} comes in Part {item.part}")

    def about_text(self) -> str:
        return f"BOXoBOX Studio {__version__}\nA code editor for RAMEN and BOXoBOX."

    def show_about(self) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("About BOXoBOX")
        box.setIconPixmap(icons.logo_pixmap(48))
        box.setText(self.about_text())
        box.open()
