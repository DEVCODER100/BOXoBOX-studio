"""Where ramen and boxobox are: each repository's own .venv, unless the user chose a path."""

import os
import sys
from pathlib import Path

from PySide6.QtCore import QSettings

REPOS = {"ramen": "ramen-lang", "boxobox": "BOXoBOX"}


def default_path(tool: str, platform: str = sys.platform) -> Path:
    windows = platform == "win32"
    folder = "Scripts" if windows else "bin"
    name = f"{tool}.exe" if windows else tool
    return Path.home() / "Projects" / REPOS[tool] / ".venv" / folder / name


class Tools:
    """The paths in use. With `settings`, the user's own choice is remembered."""

    def __init__(self, settings: QSettings | None = None):
        self.settings = settings
        self.chosen = {
            tool: settings.value(f"tools/{tool}", "", str) if settings else "" for tool in REPOS
        }

    def path(self, tool: str) -> Path:
        chosen = self.chosen[tool]
        return Path(chosen).expanduser() if chosen else default_path(tool)

    def set_path(self, tool: str, text: str) -> None:
        """An empty text goes back to the default."""
        text = text.strip()
        if text and Path(text).expanduser() == default_path(tool):
            text = ""
        self.chosen[tool] = text
        if self.settings:
            self.settings.setValue(f"tools/{tool}", text)

    def problem(self, tool: str) -> str | None:
        path = self.path(tool)
        if path.is_file() and os.access(path, os.X_OK):
            return None
        return (
            f"{tool} was not found at {path}\n"
            "Set its path in ⋯ > About BOXoBOX > Tool paths."
        )
