"""Where ramen and boxobox are.

A path the user chose wins. Else: for boxobox the copy inside the packed app, for ramen
~/.local/bin/ramen and then PATH. Last, each repository's own .venv under ~/Projects.
"""

import os
import shutil
import sys
from pathlib import Path

from PySide6.QtCore import QSettings

from .env import bundled_compiler

REPOS = {"ramen": "ramen-lang", "boxobox": "BOXoBOX"}


def default_path(tool: str, platform: str = sys.platform) -> Path:
    """The place under ~/Projects, the last one that is tried."""
    windows = platform == "win32"
    folder = "Scripts" if windows else "bin"
    name = f"{tool}.exe" if windows else tool
    return Path.home() / "Projects" / REPOS[tool] / ".venv" / folder / name


def runs(path: Path) -> bool:
    return path.is_file() and os.access(path, os.X_OK)


def places(tool: str, platform: str = sys.platform) -> list[Path]:
    """Where a tool is looked for when the user chose no path, best first."""
    found = []
    if tool == "boxobox":
        if bundled := bundled_compiler():
            found.append(bundled)
    else:
        name = f"{tool}.exe" if platform == "win32" else tool
        found.append(Path.home() / ".local" / "bin" / name)
        on_path = shutil.which(tool)
        # A relative entry in PATH would mean: whatever is in the current folder.
        if on_path and Path(on_path).is_absolute() and Path(on_path) not in found:
            found.append(Path(on_path))
    found.append(default_path(tool, platform))
    return found


def found_path(tool: str) -> Path:
    """The first place that has the tool; if none has it, the best one."""
    tried = places(tool)
    return next((path for path in tried if runs(path)), tried[0])


class Tools:
    """The paths in use. With `settings`, the user's own choice is remembered."""

    def __init__(self, settings: QSettings | None = None):
        self.settings = settings
        self.chosen = {
            tool: settings.value(f"tools/{tool}", "", str) if settings else "" for tool in REPOS
        }

    def path(self, tool: str) -> Path:
        chosen = self.chosen[tool]
        return Path(chosen).expanduser() if chosen else found_path(tool)

    def set_path(self, tool: str, text: str) -> None:
        """An empty text goes back to finding the tool automatically."""
        text = text.strip()
        if text and Path(text).expanduser() == found_path(tool):
            text = ""
        self.chosen[tool] = text
        if self.settings:
            self.settings.setValue(f"tools/{tool}", text)

    def problem(self, tool: str) -> str | None:
        path = self.path(tool)
        if runs(path):
            return None
        others = [str(p) for p in places(tool) if p != path] if not self.chosen[tool] else []
        also = f"Also looked at: {', '.join(others)}\n" if others else ""
        return (
            f"{tool} was not found at {path}\n{also}"
            "Set its path in ⋯ > About BOXoBOX > Tool paths."
        )
