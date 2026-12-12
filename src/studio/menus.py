"""Every menu and shortcut of the app, as in design/screenshots/menus.png.

Added to the design (see docs/DECISIONS.md): IR view, C view, Format file, Run tests, RAMEN prompt,
and from the plan of Part 5: Build and run, Memory limit.
Items marked `later` are shown greyed out.
"""

from dataclasses import dataclass

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QAction, QColor, QKeySequence, QPainter, QPen
from PySide6.QtWidgets import QMenu, QMenuBar, QWidget

from . import theme

SHORTCUT_LABEL = "shortcutLabel"


@dataclass(frozen=True)
class Item:
    id: str
    text: str
    shortcut: str = ""  # exactly as the menu shows it
    keys: tuple[str, ...] = ()  # QKeySequence texts, when they differ from `shortcut`
    part: int | None = None  # the part of the plan that builds it
    later: bool = False

    def sequences(self) -> list[QKeySequence]:
        texts = self.keys or ((self.shortcut,) if self.shortcut else ())
        return [QKeySequence(text) for text in texts]


MENUS: tuple[tuple[str, tuple[Item, ...]], ...] = (
    ("File", (
        Item("file.new", "New file", "Ctrl+N"),
        Item("file.new_window", "New window", "Ctrl+Shift+N", later=True),
        Item("file.open_file", "Open file…", "Ctrl+O"),
        Item("file.open_folder", "Open folder…", "Ctrl+K Ctrl+O", ("Ctrl+K, Ctrl+O",)),
        Item("file.save", "Save", "Ctrl+S"),
        Item("file.save_as", "Save as…", "Ctrl+Shift+S"),
        Item("file.auto_save", "Auto save"),
        Item("file.share", "Share…", later=True),
    )),
    ("Edit", (
        Item("edit.undo", "Undo", "Ctrl+Z"),
        Item("edit.redo", "Redo", "Ctrl+Shift+Z"),
        Item("edit.cut", "Cut", "Ctrl+X"),
        Item("edit.copy", "Copy", "Ctrl+C"),
        Item("edit.paste", "Paste", "Ctrl+V"),
        Item("edit.find", "Find", "Ctrl+F"),
        Item("edit.replace", "Replace", "Ctrl+H"),
        Item("edit.format", "Format file", part=7),
    )),
    ("Selection", (
        Item("selection.all", "Select all", "Ctrl+A"),
        Item("selection.line", "Select line", "Ctrl+L"),
        Item("selection.expand", "Expand selection", "Shift+Alt+Right", later=True),
    )),
    ("View", (
        Item("view.explorer", "Explorer", "Ctrl+Shift+E"),
        Item("view.search", "Search", "Ctrl+Shift+F"),
        Item("view.source_control", "Source control", "Ctrl+Shift+G", later=True),
        Item("view.sidebar", "Sidebar", "Ctrl+B"),
        Item("view.terminal", "Terminal", "Ctrl+`"),
        Item("view.deck", "Control deck", "Ctrl+Alt+B"),
        Item("view.ir", "IR view"),
        Item("view.c", "C view"),
    )),
    ("Go", (
        Item("go.file", "Go to file…", "Ctrl+P", later=True),
        Item("go.line", "Go to line…", "Ctrl+G"),
        Item("go.back", "Back", "Alt+Left", later=True),
        Item("go.forward", "Forward", "Alt+Right", later=True),
    )),
    ("Run", (
        Item("run.file", "Run file", "Ctrl+F5"),
        Item("run.build", "Build", "Ctrl+Shift+B"),
        Item("run.build_run", "Build and run"),
        Item("run.check", "Check for errors"),
        Item("run.tests", "Run tests", part=7),
        Item("run.memory", "Memory limit…"),
    )),
    ("Terminal", (
        # With Shift held, the ` key sends ~ on many keyboard layouts.
        Item("terminal.new", "New terminal", "Ctrl+Shift+`", ("Ctrl+Shift+`", "Ctrl+~", "Ctrl+Shift+~")),
        Item("terminal.run_current", "Run current file"),
        Item("terminal.clear", "Clear"),
        Item("terminal.prompt", "RAMEN prompt", part=7),
    )),
    ("⋯", (
        Item("more.shortcuts", "Keyboard shortcuts", later=True),
        Item("more.theme", "Color theme", later=True),
        Item("more.about", "About BOXoBOX"),
    )),
)


class DropMenu(QMenu):
    """A menu that draws the shortcut on the right, small and muted."""

    def __init__(self, title: str, parent: QWidget | None = None):
        super().__init__(title, parent)
        self.setMinimumWidth(theme.MENU_WIDTH)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.setWindowFlag(Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(theme.BORDER), 1))
        painter.setBrush(QColor(theme.PANEL))
        box = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        painter.drawRoundedRect(box, theme.RADIUS, theme.RADIUS)

        for action in self.actions():
            row = QRectF(self.actionGeometry(action))
            if action is self.activeAction() and action.isEnabled():
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(theme.RAISED))
                painter.drawRoundedRect(row, theme.RADIUS, theme.RADIUS)
            inside = row.adjusted(10, 0, -10, 0)
            enabled = action.isEnabled()
            painter.setFont(theme.font(theme.UI_SIZE))
            painter.setPen(QColor(theme.TEXT if enabled else theme.DISABLED))
            painter.drawText(inside, Qt.AlignmentFlag.AlignVCenter, action.text())
            painter.setFont(theme.font(theme.TINY_SIZE))
            painter.setPen(QColor(theme.MUTED if enabled else theme.DISABLED))
            painter.drawText(
                inside,
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                action.property(SHORTCUT_LABEL) or "",
            )


def build_menus(bar: QMenuBar) -> dict[str, QAction]:
    """Fill the menu bar and return the actions by id."""
    actions: dict[str, QAction] = {}
    for title, items in MENUS:
        menu = DropMenu(title, bar)
        bar.addMenu(menu)
        for item in items:
            action = menu.addAction(item.text)
            action.setObjectName(item.id)
            action.setProperty(SHORTCUT_LABEL, item.shortcut)
            action.setShortcuts(item.sequences())
            action.setEnabled(not item.later)
            actions[item.id] = action

    auto_save = actions["file.auto_save"]
    auto_save.setCheckable(True)
    auto_save.toggled.connect(
        lambda on: auto_save.setProperty(SHORTCUT_LABEL, "On" if on else "Off")
    )
    auto_save.setChecked(True)
    return actions


def item(action_id: str) -> Item:
    return next(i for _, items in MENUS for i in items if i.id == action_id)
