"""Run one tool at a time with QProcess: never through a shell, never blocking the window."""

import codecs
import json
import os
import signal
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QObject, QProcess, QProcessEnvironment, Signal

from .env import child_environment

REPORT_START = '{"ok": '
REPORT_MAX = 1_000_000


class ReportSplitter:
    """Passes stdout through, but holds back a last line that may be the JSON report."""

    def __init__(self):
        self.held = ""
        self.at_line_start = True

    def feed(self, text: str) -> str:
        """The part of the output that can be shown now."""
        data = self.held + text
        self.held = ""
        start = data.rfind("\n", 0, len(data) - 1) + 1  # of the last line
        tail = data[start:]
        shown = data
        if (
            (start > 0 or self.at_line_start)
            and len(tail) <= REPORT_MAX
            and (tail.startswith(REPORT_START) or REPORT_START.startswith(tail))
        ):
            self.held, shown = tail, data[:start]
        if shown:
            self.at_line_start = shown.endswith("\n")
        return shown

    def finish(self) -> tuple[str, dict | None]:
        """(what is still to show, the report if the held line is one)."""
        held, self.held = self.held, ""
        try:
            report = json.loads(held)
        except (ValueError, RecursionError):
            return held, None
        if isinstance(report, dict) and "ok" in report and isinstance(report.get("errors"), list):
            return "", report
        return held, None


@dataclass
class Result:
    exit_code: int = -1
    seconds: float = 0.0
    stopped: bool = False
    crashed: bool = False
    report: dict | None = None
    start_error: str = ""
    out: str = ""  # stdout and stderr, when they were held back
    err: str = ""


# Held stderr keeps only its end.
ERR_MAX = 500_000


class Runner(QObject):
    output = Signal(str)  # stdout (without the report) and stderr, as they arrive
    finished = Signal(object)  # a Result

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self.process: QProcess | None = None

    def is_running(self) -> bool:
        return self.process is not None

    def start(self, program: Path, args: list[str], cwd: Path | None = None,
              report: bool = True, hold_out: bool = False, hold_err: bool = False) -> None:
        """With `report`, the last stdout line is read as JSON and not shown.

        Held output is not sent out as it arrives: it comes with the Result.
        """
        assert self.process is None, "one run at a time"
        process = self.process = QProcess(self)
        environment = QProcessEnvironment()
        for name, value in child_environment(program).items():
            environment.insert(name, value)
        environment.insert("PYTHONUNBUFFERED", "1")  # or output only comes at the end
        environment.insert("PYTHONUTF8", "1")
        process.setProcessEnvironment(environment)
        if cwd:
            process.setWorkingDirectory(str(cwd))
        if os.name == "posix":
            # Its own process group, so Stop also ends what it started.
            process.setUnixProcessParameters(QProcess.UnixProcessFlag.CreateNewSession)
        self._splitter = ReportSplitter() if report else None
        self._held_out: list[str] | None = [] if hold_out else None
        self._held_err: str | None = "" if hold_err else None
        decoder = codecs.getincrementaldecoder("utf-8")
        self._out, self._err = decoder(errors="replace"), decoder(errors="replace")
        self._stopped = False
        self._clock = QElapsedTimer()
        self._clock.start()
        process.readyReadStandardOutput.connect(self._read_out)
        process.readyReadStandardError.connect(self._read_err)
        process.finished.connect(self._finished)
        process.errorOccurred.connect(self._error)
        process.start(str(program), args)

    def write(self, text: str) -> None:
        if self.process:
            self.process.write(text.encode("utf-8", errors="replace"))

    def close_input(self) -> None:
        """Tell the program there is no more input."""
        if self.process:
            self.process.closeWriteChannel()

    def stop(self) -> None:
        if self.process is None:
            return
        self._stopped = True
        pid = self.process.processId()
        if os.name == "posix" and pid > 0:
            try:
                os.killpg(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        self.process.kill()

    def shutdown(self) -> None:
        """Stop and wait, for when the window closes."""
        process = self.process
        if process:
            self.stop()
            process.waitForFinished(3000)

    def _read_out(self) -> None:
        text = self._out.decode(self.process.readAllStandardOutput().data())
        if self._splitter:
            text = self._splitter.feed(text)
        if self._held_out is not None:
            self._held_out.append(text)
        elif text:
            self.output.emit(text)

    def _read_err(self) -> None:
        text = self._err.decode(self.process.readAllStandardError().data())
        if self._held_err is not None:
            self._held_err = (self._held_err + text)[-ERR_MAX:]
        elif text:
            self.output.emit(text)

    def _finished(self, code: int, status: QProcess.ExitStatus) -> None:
        self._read_out()
        self._read_err()
        result = Result(
            exit_code=code,
            seconds=self._clock.elapsed() / 1000,
            stopped=self._stopped,
            crashed=status == QProcess.ExitStatus.CrashExit,
            out="".join(self._held_out or []),
            err=self._held_err or "",
        )
        if self._splitter:
            rest, report = self._splitter.finish()
            if self._stopped and report:
                rest, report = json.dumps(report) + "\n", None  # the program's own text
            result.report = report
            if rest:
                self.output.emit(rest)
        self._done(result)

    def _error(self, error: QProcess.ProcessError) -> None:
        # Only this error comes without `finished`.
        if error == QProcess.ProcessError.FailedToStart:
            self._done(Result(start_error=self.process.errorString()))

    def _done(self, result: Result) -> None:
        process, self.process = self.process, None
        process.deleteLater()
        self.finished.emit(result)
