from PySide6.QtWidgets import QFrame, QHBoxLayout

from .. import theme
from ..widgets import label

# Only the steps the tools really report (docs/DECISIONS.md, question a).
STEPS = ("Check", "Build")


class StatusLine(QFrame):
    """The line under the editor. Nothing gets a green tick before it has passed."""

    def __init__(self):
        super().__init__()
        self.setProperty("panel", True)
        self.setFixedHeight(theme.STATUS_LINE_HEIGHT)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(15, 0, 15, 0)
        layout.setSpacing(22)
        self.steps = {}
        for step in STEPS:
            self.steps[step] = label(f"– {step}", tone="muted", size="small")
            layout.addWidget(self.steps[step])
        layout.addStretch()
        self.summary = label("Not run yet", tone="muted", size="small")
        layout.addWidget(self.summary)
