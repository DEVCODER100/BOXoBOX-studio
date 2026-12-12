"""Format file: `ramen fmt` on a copy of the text, then one edit that Undo takes back.

The file itself is not touched, so unsaved work cannot be lost. `ramen check` comes first,
because `ramen fmt` says nothing about a file with syntax errors and leaves it unchanged.
"""

import tempfile
from dataclasses import dataclass, replace
from pathlib import Path

from PySide6.QtCore import QObject
from PySide6.QtGui import QTextCursor

from . import files, theme
from .tools.checker import NO_ANSWER, read_report
from .tools.runner import Result, Runner


def changed_part(old: str, new: str) -> tuple[int, int, str]:
    """(start, end, text): put `text` in place of old[start:end] to get `new`."""
    start, most = 0, min(len(old), len(new))
    while start < most and old[start] == new[start]:
        start += 1
    same = 0
    while same < most - start and old[-1 - same] == new[-1 - same]:
        same += 1
    return start, len(old) - same, new[start:len(new) - same]


def utf16_length(text: str) -> int:
    return len(text.encode("utf-16-le", errors="surrogatepass")) // 2


def replace_text(editor, new: str) -> None:
    """Change the editor's text to `new` as one undo step, keeping line and view."""
    old = editor.text()
    start, end, text = changed_part(old, new)
    cursor = editor.textCursor()
    line, column = cursor.blockNumber(), cursor.positionInBlock()
    scroll = editor.verticalScrollBar().value()

    edit = QTextCursor(editor.document())
    edit.setPosition(utf16_length(old[:start]))
    edit.setPosition(utf16_length(old[:end]), QTextCursor.MoveMode.KeepAnchor)
    edit.insertText(text)

    block = editor.document().findBlockByNumber(min(line, editor.blockCount() - 1))
    cursor.setPosition(block.position() + min(column, block.length() - 1))
    editor.setTextCursor(cursor)
    editor.verticalScrollBar().setValue(scroll)


@dataclass
class Job:
    editor: object
    revision: int
    folder: tempfile.TemporaryDirectory
    copy: Path


class Formatter(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.runner = Runner(self)
        self.runner.finished.connect(self._finished)
        self._then = None

    def busy(self) -> bool:
        return self.runner.is_running()

    def shutdown(self) -> None:
        self._then = None
        self.runner.shutdown()

    def format_file(self) -> None:
        window = self.window
        if window.editor_area.current() is None:
            window.status_bar.set_note("Open a file first")
            return
        editor = window.file_editor()
        if editor is None or self.busy():
            return
        if editor.path is not None and editor.path.suffix != ".rmn":
            window.status_bar.set_note("Only .rmn files can be formatted")
            return
        if problem := window.tools.problem("ramen"):
            window.show_error(problem)
            return
        folder = tempfile.TemporaryDirectory(prefix="boxobox-studio-fmt-")
        copy = Path(folder.name) / (editor.path.name if editor.path else "untitled.rmn")
        job = Job(editor, editor.document().revision(), folder, copy)
        try:
            files.write(copy, editor.text())
        except files.FileError as error:
            self._end(job, str(error))
            return
        window.status_bar.set_note("Formatting…")
        self._run(job, "check", ["--json"], self._checked)

    def _run(self, job: Job, command: str, flags: list[str], then) -> None:
        self._then = lambda result: then(job, result)
        self.runner.start(
            self.window.tools.path("ramen"), [command, str(job.copy), *flags],
            cwd=job.copy.parent, report=command == "check",
            hold_out=command != "check", hold_err=True,
        )

    def _finished(self, result: Result) -> None:
        then, self._then = self._then, None
        if then:
            then(result)

    def _checked(self, job: Job, result: Result) -> None:
        problems = read_report(result.report)
        if problems is None:
            self._end(job, f"Not formatted. {NO_ANSWER}")
            return
        if errors := [p for p in problems if p.type == "SyntaxError"]:
            self._show(job, errors)
            self._end(job, "Not formatted: fix the syntax error first")
            return
        self._run(job, "fmt", [], self._formatted)

    def _formatted(self, job: Job, result: Result) -> None:
        if result.start_error or result.crashed or result.exit_code != 0:
            self._message((result.err or result.out or result.start_error).rstrip("\n"))
            self._end(job, "Not formatted: ramen fmt failed")
            return
        try:
            new = files.read(job.copy).text
        except files.FileError as error:
            self._end(job, str(error))
            return
        editor = job.editor
        if editor not in self.window.editor_area.editors():
            self._end(job, "")
        elif editor.document().revision() != job.revision:
            self._end(job, "Not formatted: the text changed meanwhile. Try again.")
        elif new == editor.text():
            self._end(job, "Already formatted")
        else:
            replace_text(editor, new)
            self._end(job, "Formatted. Ctrl+Z takes it back.")

    def _show(self, job: Job, problems: list) -> None:
        """The errors, about the user's file and not the copy, with a clickable line."""
        path = job.editor.path
        name = path.name if path else job.editor.untitled
        for problem in problems:
            where = f"line {problem.line}"
            text = f"{problem.type}: {problem.message}\n  --> {name}, {where}, column {problem.column}"
            link = replace(problem, file=path) if path and problem.line else None
            self._message(text, link, where)

    def _message(self, text: str, link=None, linked: str = "") -> None:
        self.window.set_panel(self.window.output_panel, True)
        self.window.output_panel.message(text, theme.RED, link, linked)

    def _end(self, job: Job, note: str) -> None:
        job.folder.cleanup()
        self.window.status_bar.set_note(note)
