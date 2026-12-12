from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout

from .. import theme
from ..widgets import label


class EditorArea(QFrame):
    """The tab strip and the editor. The editor itself comes in Part 2."""

    def __init__(self):
        super().__init__()
        self.setProperty("panel", True)
        self.setMinimumSize(theme.EDITOR_MIN_WIDTH, theme.EDITOR_MIN_HEIGHT)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)

        self.tab_strip = QFrame()
        self.tab_strip.setObjectName("tabStrip")
        self.tab_strip.setFixedHeight(theme.TAB_STRIP_HEIGHT)
        tabs = QHBoxLayout(self.tab_strip)
        tabs.setContentsMargins(10, 8, 10, 0)
        tabs.addStretch()
        layout.addWidget(self.tab_strip)

        layout.addStretch()
        for text in ("No file open", "Open a file with Ctrl+O"):
            hint = label(text, tone="muted")
            layout.addWidget(hint, 0, Qt.AlignmentFlag.AlignHCenter)
            layout.addSpacing(6)
        layout.addStretch()
