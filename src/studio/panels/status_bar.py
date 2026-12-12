from PySide6.QtWidgets import QFrame, QHBoxLayout

from .. import theme
from ..widgets import label


class StatusBar(QFrame):
    """The bottom line. The git branch stays hidden until Part 8."""

    def __init__(self):
        super().__init__()
        self.setObjectName("statusBar")
        self.setFixedHeight(theme.STATUS_BAR_HEIGHT)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 1, 14, 0)
        layout.setSpacing(18)
        self.problems = label("Not checked", tone="muted", size="tiny")
        self.result = label("", tone="muted", size="tiny")  # of the last run
        self.note = label("Ready", tone="muted", size="tiny")
        self.auto_save = label("Auto save on", tone="muted", size="tiny")
        self.language = label("RAMEN", tone="muted", size="tiny")
        layout.addWidget(self.problems)
        layout.addWidget(self.result)
        layout.addStretch()
        for item in (self.note, self.auto_save, self.language):
            layout.addWidget(item)

    def set_errors(self, count: int | None) -> None:
        """None means not checked."""
        if count is None:
            self.problems.setText("Not checked")
        else:
            self.problems.setText(f"{count} error{'' if count == 1 else 's'}")

    def set_note(self, text: str) -> None:
        self.note.setText(text)

    def set_result(self, text: str) -> None:
        self.result.setText(text)

    def set_auto_save(self, on: bool) -> None:
        self.auto_save.setText(f"Auto save {'on' if on else 'off'}")
