"""Small helpers shared by the panels."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QPushButton


def label(text: str, tone: str = "", size: str = "", strong: bool = False) -> QLabel:
    result = QLabel(text)
    result.setProperty("tone", tone)
    result.setProperty("textSize", size)
    result.setProperty("strong", strong)
    return result


def button(text: str, kind: str) -> QPushButton:
    result = QPushButton(text)
    result.setProperty("kind", kind)
    result.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    result.setCursor(Qt.CursorShape.PointingHandCursor)
    return result


def panel() -> QFrame:
    """A rounded box with a border."""
    result = QFrame()
    result.setProperty("panel", True)
    return result


def restyle(widget) -> None:
    """Apply the style sheet again after a property changed."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
