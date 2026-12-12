from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QVBoxLayout

from .. import icons, theme
from ..widgets import button, restyle

# id, name, enabled ("Source control" is a Later item)
BUTTONS = (
    ("explorer", "Explorer", True),
    ("search", "Search", True),
    ("source_control", "Source control", False),
    ("run", "Run file", True),
)


class ActivityBar(QFrame):
    clicked = Signal(str)

    def __init__(self):
        super().__init__()
        self.setProperty("panel", True)
        self.setFixedWidth(theme.ACTIVITY_BAR_OUTER)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 12, 0, 12)
        layout.setSpacing(12)

        self.buttons = {}
        for key, name, enabled in BUTTONS:
            item = button("", "activity")
            item.setFixedSize(44, 44)
            item.setIcon(icons.icon(key, theme.MUTED, 22))
            item.setIconSize(QSize(22, 22))
            item.setAccessibleName(name)
            item.setToolTip(name if enabled else f"{name} (later)")
            item.setEnabled(enabled)
            item.clicked.connect(lambda _=False, k=key: self.clicked.emit(k))
            layout.addWidget(item, 0, Qt.AlignmentFlag.AlignHCenter)
            self.buttons[key] = item
        layout.addStretch()

    def set_active(self, active: str | None) -> None:
        for key, item in self.buttons.items():
            on = key == active
            item.setProperty("active", on)
            item.setIcon(icons.icon(key, theme.TEXT if on else theme.MUTED, 22))
            restyle(item)
