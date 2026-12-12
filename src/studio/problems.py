"""Errors: check after each save, and show what check and Run found.

The list holds the errors of the current tab's file and of the last run.
"""

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject

from . import files
from .tools.checker import WAIT_MS, Checker, Problem, problem_from


@dataclass
class Checked:
    """The last answer for one editor."""

    path: Path
    text: str  # what was checked
    problems: list[Problem]
    failure: str = ""


def same_file(one: Path | None, other: Path | None) -> bool:
    return one is not None and other is not None and one.resolve() == other.resolve()


class ProblemControl(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.checker = Checker(self)
        self.checker.finished.connect(self._checked)
        self.run_problems: list[tuple[Problem, bytes | None]] = []  # with the file as run
        area = window.editor_area
        area.opened.connect(
            lambda editor: editor.saved.connect(lambda e=editor: self._saved(e))
        )
        area.current_changed.connect(self._current_changed)
        window.right_panel.problem_list.clicked.connect(self.go_to)
        window.output_panel.link_clicked.connect(self.go_to)

    # Checking

    def check_now(self) -> None:
        """Run > Check for errors."""
        window = self.window
        editor = window.editor_area.current()
        if editor is None:
            window.status_bar.set_note("Open a file to check it")
            return
        if window.file_editor() is None:
            return
        if problem := window.tools.problem("ramen"):
            window.show_error(problem)
            return
        unsaved = editor.path is None or editor.is_modified() or not editor.path.is_file()
        if unsaved and not window.save_editor(editor):
            window.status_bar.set_note("Not checked: the file was not saved")
            return
        if editor.path.suffix != ".rmn":
            window.status_bar.set_note("Only .rmn files are checked")
            return
        if editor.changed_on_disk():
            window.status_bar.set_note("Not checked: the file changed on disk. Save it first.")
            return
        window.set_panel(window.right_panel, True)
        window.right_panel.sections["problems"].set_open(True)
        self.check(editor, wait=0)

    def check(self, editor, wait: int = WAIT_MS) -> None:
        """Check the file of `editor`, if the file holds the text that is shown."""
        path = editor.path
        if path is None or path.suffix != ".rmn" or editor.is_modified():
            return
        if editor.changed_on_disk():
            return
        if problem := self.window.tools.problem("ramen"):
            editor.checked = Checked(path, editor.text(), [], problem.splitlines()[0])
            self.refresh()
            return
        ticket = (editor, path, editor.text())
        self.checker.request(self.window.tools.path("ramen"), path, ticket, wait)

    def _checked(self, ticket, problems, failure: str) -> None:
        editor, path, text = ticket
        if editor not in self.window.editor_area.editors():
            return
        if editor.path != path or editor.text() != text or editor.changed_on_disk():
            return  # the answer is about other text
        editor.checked = Checked(path, text, problems or [], failure)
        editor.marked = None  # place the underlines again
        if failure:
            self.window.status_bar.set_note(failure)
        self.refresh()

    def _saved(self, editor) -> None:
        # A run error is about the file as it was run.
        self.run_problems = [
            (p, disk) for p, disk in self.run_problems
            if p.file is None or files.on_disk(p.file) == disk
        ]
        self.refresh()
        if editor is self.window.editor_area.current():
            self.check(editor)

    def _current_changed(self) -> None:
        editor = self.window.editor_area.current()
        if editor is not None:
            checked = self._answer(editor)
            if checked is None or checked.failure or checked.text != editor.text():
                self.check(editor)
        self.refresh()

    # Run

    def set_run_errors(self, errors: list[dict]) -> None:
        found = [problem_from(e) for e in errors]
        self.run_problems = [(p, files.on_disk(p.file) if p.file else None) for p in found]
        self.refresh()

    # Showing

    def _answer(self, editor) -> Checked | None:
        """The check of this editor, unless the file has another name since."""
        checked = editor.checked
        return checked if checked and checked.path == editor.path else None

    def refresh(self) -> None:
        window = self.window
        current = window.editor_area.current()
        checked = self._answer(current) if current else None
        found = list(checked.problems) if checked else []
        for problem, _ in self.run_problems:
            if not any(self._same(problem, other) for other in found):
                found.append(problem)
        known = bool(found) or (checked is not None and not checked.failure)
        window.right_panel.problem_list.show_problems(
            found if known else None,
            current.path if current else None,
            checked.failure if checked else "",
        )
        window.status_bar.set_errors(len(found) if known else None)
        for editor in window.editor_area.editors():
            self._mark(editor)
        window.build.show_steps()

    def _same(self, one: Problem, other: Problem) -> bool:
        return (one.line, one.column, one.message) == (other.line, other.column, other.message) and (
            same_file(one.file, other.file)
        )

    def _mark(self, editor) -> None:
        checked = self._answer(editor)
        marks = list(checked.problems) if checked else []
        for problem, _ in self.run_problems:
            if same_file(problem.file, editor.path):
                if not any(self._same(problem, other) for other in marks):
                    marks.append(problem)
        if marks != editor.marked:  # or underlines that moved with the text would jump back
            editor.set_problems(marks)

    def go_to(self, problem: Problem) -> None:
        window = self.window
        path = problem.file
        editor = window.editor_area.current()
        if path is not None and not (editor and same_file(editor.path, path)):
            if not window.open_path(path):
                return
            editor = window.editor_area.current()
        if editor is None:
            return
        if problem.line is not None:
            editor.go_to(problem.line, problem.column or 1)
        editor.setFocus()
