"""`ramen check <file> --json`, after a short wait, one at a time."""

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from .runner import Result, Runner

WAIT_MS = 300  # quiet time before a check starts
NO_ANSWER = "Could not check: ramen's answer could not be read."


@dataclass(frozen=True)
class Problem:
    """One error of a JSON report. `line` and `column` count from 1, in characters."""

    type: str
    message: str
    fix: str = ""
    file: Path | None = None
    line: int | None = None
    column: int | None = None


def problem_from(error: dict) -> Problem:
    def text(key: str) -> str:
        value = error.get(key)
        return value if isinstance(value, str) else ""

    def number(key: str) -> int | None:
        value = error.get(key)
        return value if type(value) is int and value > 0 else None

    return Problem(
        type=text("type") or "Error",
        message=text("message"),
        fix=text("fix"),
        file=Path(text("file")) if text("file") else None,
        line=number("line"),
        column=number("column"),
    )


def read_report(report: dict | None) -> list[Problem] | None:
    """The errors of a check, or None when the answer makes no sense."""
    if report is None:
        return None
    problems = [problem_from(e) for e in report["errors"] if isinstance(e, dict)]
    if not problems and report["ok"] is not True:
        return None
    return problems


class Checker(QObject):
    """A new request cancels the one before it, waiting or already running."""

    finished = Signal(object, object, str)  # the ticket, [Problem] or None, why it failed

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self.runner: Runner | None = None  # of the check that is running
        self._next = None  # (program, path, ticket) waiting to start
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._start)

    def busy(self) -> bool:
        return self._next is not None or self.runner is not None

    def request(self, program: Path, path: Path, ticket: object, wait: int = WAIT_MS) -> None:
        self.cancel()
        self._next = (program, path, ticket)
        self.timer.start(wait)

    def cancel(self) -> None:
        self.timer.stop()
        self._next = None
        if runner := self.runner:
            self.runner = None  # its answer is no longer wanted
            runner.stop()

    def shutdown(self) -> None:
        """Cancel and wait, for when the window closes."""
        runner = self.runner
        self.cancel()
        if runner and runner.process:
            runner.process.waitForFinished(3000)

    def _start(self) -> None:
        program, path, ticket = self._next
        self._next = None
        runner = self.runner = Runner(self)
        runner.finished.connect(lambda result, r=runner, t=ticket: self._done(r, t, result))
        runner.start(program, ["check", str(path), "--json"], cwd=path.parent)

    def _done(self, runner: Runner, ticket: object, result: Result) -> None:
        runner.deleteLater()
        if runner is not self.runner:
            return  # cancelled
        self.runner = None
        if result.start_error:
            self.finished.emit(ticket, None, f"Could not start ramen: {result.start_error}")
            return
        problems = read_report(result.report)
        self.finished.emit(ticket, problems, "" if problems is not None else NO_ANSWER)
