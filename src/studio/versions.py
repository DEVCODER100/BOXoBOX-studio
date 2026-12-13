"""Ask ramen and boxobox which RAMEN they are for, and compare."""

import re
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from .tools.runner import Result, Runner

RAMEN = re.compile(r"RAMEN (\d+\.\d+)")  # the first two numbers
RELEASE = re.compile(r"boxobox-compiler ([^,\s]+)")


def compiler_version(boxobox: Path) -> str | None:
    """The compiler's own version, which `--version` does not tell.

    A release has it in the file BOXOBOX_RELEASE: next to the program in the packed app,
    one folder up where the compiler is installed alone.
    """
    folder = boxobox.resolve().parent
    for place in (folder, folder.parent):
        try:
            found = RELEASE.search((place / "BOXOBOX_RELEASE").read_text("utf-8"))
        except (OSError, UnicodeDecodeError):
            continue
        return found[1] if found else None
    return None


def mismatch(ramen: str, boxobox: str) -> str | None:
    """A warning when the two version lines are for different RAMEN versions."""
    one, two = RAMEN.search(ramen), RAMEN.search(boxobox)
    if not one or not two or one[1] == two[1]:
        return None
    return (
        f"Warning: RAMEN {one[1]} is installed, but the compiler is for RAMEN {two[1]}. "
        "Build may not work as expected."
    )


class Versions(QObject):
    """Runs `--version` of both tools. `finished` comes when both have answered."""

    finished = Signal()

    def __init__(self, tools, parent: QObject | None = None):
        super().__init__(parent)
        self.tools = tools
        self.lines: dict[str, str] = {}  # tool -> its version line, or why there is none
        self.warning: str | None = None
        self._runners: dict[str, Runner] = {}
        self._answers: dict[str, str] = {}

    def start(self) -> None:
        self.shutdown()  # an older question, maybe about other paths
        self.lines, self._answers, self.warning = {}, {}, None
        asked = []
        for tool in ("ramen", "boxobox"):
            if problem := self.tools.problem(tool):
                self.lines[tool] = problem
                continue
            runner = self._runners[tool] = Runner(self)
            runner.finished.connect(lambda result, t=tool: self._answered(t, result))
            asked.append(tool)
        for tool in asked:
            self._runners[tool].start(
                self.tools.path(tool), ["--version"], report=False, hold_out=True, hold_err=True
            )
        if not asked:
            self.finished.emit()

    def shutdown(self) -> None:
        for runner in self._runners.values():
            runner.finished.disconnect()
            runner.shutdown()
            runner.deleteLater()
        self._runners = {}

    def _answered(self, tool: str, result: Result) -> None:
        self._runners.pop(tool).deleteLater()
        answer = result.out.strip()
        if result.exit_code == 0 and answer:
            self.lines[tool] = self._answers[tool] = answer.splitlines()[0]
            if tool == "boxobox" and (version := compiler_version(self.tools.path(tool))):
                self.lines[tool] += f", compiler version {version}"
        else:
            self.lines[tool] = f"{tool} did not tell its version."
        if not self._runners:
            self.warning = mismatch(self._answers.get("ramen", ""), self._answers.get("boxobox", ""))
            self.finished.emit()
