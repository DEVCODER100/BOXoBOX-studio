from PySide6.QtWidgets import QFrame, QHBoxLayout

from .. import theme
from ..widgets import label

# Only the steps the tools really report (docs/DECISIONS.md, question a).
STEPS = ("Check", "Build")
# (sign, color) by state: passed, failed, not done
MARKS = {True: ("✓", theme.GREEN), False: ("✗", theme.RED), None: ("–", theme.MUTED)}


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
            self.steps[step] = label("", size="small")
            self.set_step(step, None)
            layout.addWidget(self.steps[step])
        layout.addStretch()
        self.summary = label("Not run yet", tone="muted", size="small")
        layout.addWidget(self.summary)

    def set_step(self, step: str, state: bool | None) -> None:
        sign, color = MARKS[state]
        text = step if state is not None else f'<span style="color: {theme.MUTED}">{step}</span>'
        self.steps[step].setText(f'<span style="color: {color}">{sign}</span> {text}')
        self.steps[step].setAccessibleName(
            f"{step}: {'passed' if state else 'not done' if state is None else 'failed'}"
        )
