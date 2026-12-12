from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from .. import icons, theme
from ..widgets import button, label

# id, title, open at start
SECTIONS = (
    ("boxes", "Compiler boxes", True),
    ("variables", "Variables", True),
    ("problems", "Problems", True),
    ("outline", "Outline", False),
    ("settings", "Editor settings", True),
    ("changes", "Changes", False),
)


class Section(QFrame):
    """A titled box that opens and closes."""

    def __init__(self, title: str, open_: bool):
        super().__init__()
        self.setProperty("panel", True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(1, 1, 1, 1)
        outer.setSpacing(0)

        self.header = button("", "section")
        self.header.setAccessibleName(title)
        self.header.setFixedHeight(32)
        row = QHBoxLayout(self.header)
        row.setContentsMargins(12, 0, 12, 0)
        name = label(title, size="small", strong=True)
        self.arrow = label("")
        for part in (name, self.arrow):
            part.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        row.addWidget(name)
        row.addStretch()
        row.addWidget(self.arrow)
        self.header.clicked.connect(lambda: self.set_open(not self.is_open()))
        outer.addWidget(self.header)

        self.body = QWidget()
        self.rows = QVBoxLayout(self.body)
        self.rows.setContentsMargins(12, 8, 12, 8)
        self.rows.setSpacing(6)
        outer.addWidget(self.body)
        self.set_open(open_)

    def is_open(self) -> bool:
        return not self.body.isHidden()

    def set_open(self, open_: bool) -> None:
        self.body.setVisible(open_)
        shape = "chevron_up" if open_ else "chevron_down"
        self.arrow.setPixmap(icons.pixmap(shape, theme.MUTED, 12))

    def add_row(self, name: str, value: str = "") -> None:
        row = QHBoxLayout()
        row.addWidget(label(name, tone="" if value else "muted"))
        row.addStretch()
        if value:
            row.addWidget(label(value, tone="muted"))
        self.rows.addLayout(row)


class Stepper(QWidget):
    """A label with minus and plus buttons around a number."""

    def __init__(self, name: str, value: int, low: int, high: int):
        super().__init__()
        self.value, self.low, self.high = value, low, high
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        row.addWidget(label(name), 1)
        self.minus = button("−", "outline")
        self.number = label(str(value))
        self.plus = button("+", "outline")
        self.number.setFixedWidth(24)
        self.number.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for item, word, step in ((self.minus, "down", -1), (self.plus, "up", 1)):
            item.setFixedSize(28, 26)
            item.setAccessibleName(f"{name} {word}")
            item.clicked.connect(lambda _=False, s=step: self.set_value(self.value + s))
        row.addWidget(self.minus)
        row.addWidget(self.number)
        row.addWidget(self.plus)

    def set_value(self, value: int) -> None:
        self.value = max(self.low, min(self.high, value))
        self.number.setText(str(self.value))


class RightPanel(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setMinimumWidth(theme.RIGHT_PANEL_MIN)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)

        column = QWidget()
        column.setObjectName("rightColumn")
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.open_all = button("Open all", "outline")
        self.close_all = button("Close all", "outline")
        for item, open_ in ((self.open_all, True), (self.close_all, False)):
            item.setFixedHeight(24)
            item.setStyleSheet(f"font-size: {theme.TINY_SIZE}px;")
            item.clicked.connect(lambda _=False, o=open_: self.set_all(o))
            buttons.addWidget(item, 1)
        layout.addLayout(buttons)

        self.sections = {}
        for key, title, open_ in SECTIONS:
            self.sections[key] = Section(title, open_)
            layout.addWidget(self.sections[key])
        layout.addStretch()
        self.setWidget(column)
        column.setAutoFillBackground(False)

        self.sections["boxes"].add_row("Check", "–")
        self.sections["boxes"].add_row("Build", "–")
        self.sections["variables"].add_row("No variables yet")
        self.sections["problems"].add_row("Errors", "–")
        self.sections["outline"].add_row("No functions yet")
        self.sections["changes"].add_row("Comes later")
        self.text_size = Stepper("Text size", theme.TEXT_SIZE, theme.TEXT_SIZE_MIN, theme.TEXT_SIZE_MAX)
        self.line_gap = Stepper("Line gap", theme.LINE_GAP, theme.LINE_GAP_MIN, theme.LINE_GAP_MAX)
        self.sections["settings"].rows.addWidget(self.text_size)
        self.sections["settings"].rows.addWidget(self.line_gap)

    def set_all(self, open_: bool) -> None:
        for section in self.sections.values():
            section.set_open(open_)
