"""All colors, sizes and fonts of the app, and the style sheet built from them."""

from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase

ASSETS = Path(__file__).parent / "assets"
LOGO = ASSETS / "logos" / "boxobox-icon.svg"
RAMEN_LOGO = ASSETS / "logos" / "ramen-icon.svg"

# Colors
BACKGROUND = "#17151C"
PANEL = "#1C1A22"
RAISED = "#26232E"
BORDER = "#302C39"
TEXT = "#DEDBE6"
MUTED = "#948FA0"
GREEN = "#8FD6AE"
PURPLE = "#B9A4F0"
PINK = "#E89AC4"
RED = "#E88590"
BLUE = "#86BFE8"
# Derived from the colors above
DISABLED = "#5D5967"  # greyed out "Later" items
GREEN_HOVER = "#A5E0C0"
SELECTION = "#423C52"  # selected code, visible on the current-line shade

RADIUS = 6
GAP = 10
BORDER_WIDTH = 1

# Sizes in pixels. These are the space inside a panel; the *_OUTER
# values add the panel's padding and border.
ACTIVITY_BAR_WIDTH = 60
ACTIVITY_BAR_OUTER = ACTIVITY_BAR_WIDTH + 2 * BORDER_WIDTH
SIDEBAR_WIDTH = 200
SIDEBAR_PADDING = 12
SIDEBAR_OUTER = SIDEBAR_WIDTH + 2 * (SIDEBAR_PADDING + BORDER_WIDTH)
RIGHT_PANEL_WIDTH = 290
OUTPUT_HEIGHT = 190
OUTPUT_PADDING_Y = 10
OUTPUT_PADDING_X = 16
OUTPUT_OUTER = OUTPUT_HEIGHT + 2 * (OUTPUT_PADDING_Y + BORDER_WIDTH)

TOP_BAR_HEIGHT = 46
STATUS_LINE_HEIGHT = 34
STATUS_BAR_HEIGHT = 24
TAB_STRIP_HEIGHT = 42
MENU_WIDTH = 298
MENU_PADDING = 8

# Smallest sizes when the user drags a border
SIDEBAR_MIN = 140
RIGHT_PANEL_MIN = 230
OUTPUT_MIN = 110  # header, a line of output and the input box
EDITOR_MIN_WIDTH = 300
EDITOR_MIN_HEIGHT = 120

WINDOW_WIDTH = 1440
WINDOW_HEIGHT = 900
WINDOW_MIN_WIDTH = 940
WINDOW_MIN_HEIGHT = 540

# Editor settings
TEXT_SIZE, TEXT_SIZE_MIN, TEXT_SIZE_MAX = 15, 11, 24
LINE_GAP, LINE_GAP_MIN, LINE_GAP_MAX = 20, 14, 28

# Fonts
UI_FONT = "Figtree"
CODE_FONT = "JetBrains Mono"
UI_SIZE = 14
SMALL_SIZE = 13
TINY_SIZE = 12


def load_fonts() -> list[str]:
    """Register the bundled fonts and return their family names."""
    families: set[str] = set()
    for path in sorted((ASSETS / "fonts").glob("*.ttf")):
        font_id = QFontDatabase.addApplicationFont(str(path))
        if font_id < 0:
            raise RuntimeError(f"Could not load the font {path}")
        families.update(QFontDatabase.applicationFontFamilies(font_id))
    return sorted(families)


def font(size: int = UI_SIZE, family: str = UI_FONT, weight=QFont.Weight.Normal) -> QFont:
    result = QFont(family)
    result.setPixelSize(size)
    result.setWeight(weight)
    return result


def stylesheet() -> str:
    return f"""
QWidget {{ color: {TEXT}; font-family: "{UI_FONT}"; font-size: {UI_SIZE}px; }}
QMainWindow, QDialog, #root, #topBar {{ background: {BACKGROUND}; }}
QToolTip {{ background: {RAISED}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px 8px; }}

QLabel {{ background: transparent; }}
QLabel[tone="muted"] {{ color: {MUTED}; }}
QLabel[textSize="small"] {{ font-size: {SMALL_SIZE}px; }}
QLabel[textSize="tiny"] {{ font-size: {TINY_SIZE}px; }}
QLabel[strong="true"] {{ font-weight: 600; }}

QFrame[panel="true"] {{
    background: {PANEL}; border: {BORDER_WIDTH}px solid {BORDER}; border-radius: {RADIUS}px;
}}

#setupPage, #setupPage > QWidget, #setupContent {{ background: transparent; border: 0; }}

QMenuBar {{ background: transparent; border: 0; font-size: {SMALL_SIZE}px; spacing: 6px; }}
QMenuBar::item {{ background: transparent; padding: 5px 10px; border-radius: {RADIUS}px; }}
QMenuBar::item:selected, QMenuBar::item:pressed {{ background: {RAISED}; }}

/* DropMenu paints itself; this only sets the sizes. */
QMenu {{ background: transparent; border: 1px solid transparent; padding: {MENU_PADDING - 1}px; }}
QMenu::item {{ padding: 8px 10px; }}

QPushButton {{
    background: transparent; border: 1px solid transparent; border-radius: {RADIUS}px;
    font-size: {SMALL_SIZE}px;
}}
QPushButton[kind="quiet"] {{ color: {MUTED}; padding: 4px 7px; }}
QPushButton[kind="quiet"]:hover {{ color: {TEXT}; background: {RAISED}; }}
QPushButton[kind="outline"] {{ color: {MUTED}; border-color: {BORDER}; background: {PANEL}; }}
QPushButton[kind="outline"]:hover {{ color: {TEXT}; background: {RAISED}; }}
QPushButton[kind="outline"]:disabled {{ color: {DISABLED}; background: transparent; }}
QPushButton[kind="run"] {{
    background: {GREEN}; color: {BACKGROUND}; font-weight: 600; padding: 4px 15px;
}}
QPushButton[kind="run"]:hover {{ background: {GREEN_HOVER}; }}
QPushButton:focus {{ border-color: {MUTED}; }}
QDialog QPushButton {{ border-color: {BORDER}; background: {PANEL}; padding: 4px 20px; }}

QPushButton[kind="activity"] {{ border: 0; border-left: 2px solid transparent; border-radius: 0; }}
QPushButton[kind="activity"]:hover, QPushButton[kind="activity"]:focus {{ background: {RAISED}; }}
QPushButton[kind="activity"][active="true"] {{ border-left-color: {PINK}; }}

QTabBar {{ background: transparent; }}
QTabBar::tab {{
    background: transparent; color: {MUTED}; padding: 8px 8px 8px 18px; margin-right: 4px;
    border-top: 1px solid transparent;
    border-top-left-radius: {RADIUS}px; border-top-right-radius: {RADIUS}px;
}}
QTabBar::tab:selected {{ background: {PANEL}; color: {TEXT}; border-top-color: {PINK}; }}
QPushButton[kind="tabClose"] {{ color: {MUTED}; padding: 0 5px; margin-right: 6px; border: 0; }}
QPushButton[kind="tabClose"]:hover {{ color: {TEXT}; background: {RAISED}; }}

QPushButton[kind="section"] {{ border: 0; border-radius: {RADIUS - 1}px; }}
QPushButton[kind="section"]:hover, QPushButton[kind="section"]:focus {{ background: {RAISED}; }}

#tabStrip {{
    background: {RAISED};
    border-top-left-radius: {RADIUS - 1}px; border-top-right-radius: {RADIUS - 1}px;
}}

QPlainTextEdit {{
    background: transparent; border: 0; color: {TEXT};
    font-family: "{CODE_FONT}"; font-size: {SMALL_SIZE}px;
    selection-background-color: {BORDER}; selection-color: {TEXT};
}}

QPlainTextEdit#codeEditor {{
    font-size: {TEXT_SIZE}px; selection-background-color: {SELECTION};
}}

#findBar {{ border-bottom: 1px solid {BORDER}; }}
QLineEdit {{
    background: {BACKGROUND}; border: 1px solid {BORDER}; border-radius: {RADIUS}px;
    padding: 3px 8px; font-size: {SMALL_SIZE}px; selection-background-color: {SELECTION};
}}
QLineEdit:focus {{ border-color: {MUTED}; }}
#findBar QPushButton {{ padding: 3px 10px; }}
#findBar QPushButton:checked {{ background: {RAISED}; color: {TEXT}; border-color: {MUTED}; }}

QTreeView#explorer {{ background: transparent; border: 0; outline: 0; show-decoration-selected: 0; }}
QTreeView#explorer::item {{ padding: 5px 4px; border-radius: {RADIUS}px; color: {TEXT}; }}
QTreeView#explorer::item:hover {{ background: {RAISED}; }}
QTreeView#explorer::item:selected {{ background: {RAISED}; }}
QTreeView#explorer::branch {{ background: transparent; }}

QScrollArea, #rightColumn {{ background: transparent; border: 0; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; margin: 0; }}
QScrollBar::handle {{ background: {BORDER}; border-radius: 4px; min-height: 30px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QSplitter::handle {{ background: transparent; }}

QPushButton[kind="outlineRow"] {{ border: 1px solid transparent; }}
QPushButton[kind="outlineRow"]:hover {{ background: {RAISED}; }}
QPushButton[kind="outlineRow"]:focus {{ border-color: {MUTED}; }}

#problemRow {{ border: 1px solid transparent; border-radius: {RADIUS}px; }}
#problemRow:hover {{ background: {RAISED}; }}
#problemRow:focus {{ border-color: {MUTED}; }}

#statusBar {{ background: {BACKGROUND}; border-top: 1px solid {BORDER}; }}
"""
