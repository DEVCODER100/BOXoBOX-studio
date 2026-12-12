"""Build: `ramen check --native`, then `boxobox build`, and for Build and run the program."""

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QObject

from . import theme
from .problems import Checked
from .tools.checker import NO_ANSWER, Problem, problem_from
from .tools.runner import Result

# The error block that boxobox and compiled programs print (docs/CLI.md, "Text output").
ERROR_AT = re.compile(
    r"^(?P<type>\w+): (?P<message>.*)\n  --> (?P<file>.+), line (?P<line>\d+)"
    r"(?:, column (?P<column>\d+))?(?: \(in .+\))?$",
    re.MULTILINE,
)
FIX = re.compile(r"^Fix: (.*)$", re.MULTILINE)
HELD_BACK = "A compiled program may show its output only when it ends."


def output_path(source: Path, platform: str = sys.platform) -> Path:
    """build/<name> next to the file."""
    name = f"{source.stem}.exe" if platform == "win32" else source.stem
    return source.parent / "build" / name


def error_in_text(text: str, folder: Path) -> dict | None:
    """The error in a tool's text, shaped like one of a JSON report."""
    found = ERROR_AT.search(text)
    if not found:
        return None
    fix = FIX.search(text, found.end())
    path = folder / found["file"]
    return {
        "type": found["type"],
        "message": found["message"],
        "fix": fix[1] if fix else "",
        "file": str(path) if path.is_file() else None,
        "line": int(found["line"]),
        "column": int(found["column"] or 1),
    }


def native_answer(text: str) -> list | dict | None:
    """The list of functions, or the report of a file with errors, or None if unreadable."""
    try:
        answer = json.loads(text)
        if isinstance(answer, dict):
            errors = [e for e in answer["errors"] if isinstance(e, dict)]
            return {"errors": errors} if errors else None
        if all(isinstance(f["function"], str) and isinstance(f["reasons"], list)
               and isinstance(f["compilable"], bool) for f in answer):
            return answer
    except (ValueError, RecursionError, KeyError, TypeError):
        pass
    return None


@dataclass
class Job:
    """One press of Build."""

    editor: object
    source: Path
    text: str
    revision: int
    then_run: bool
    clock: QElapsedTimer


class BuildControl(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.built: dict = {}  # editor -> (text, passed) of its last build
        area = window.editor_area
        area.opened.connect(
            lambda editor: editor.textChanged.connect(self.show_steps)
        )
        area.current_changed.connect(self.show_steps)

    # The line under the editor

    def step_states(self) -> dict[str, bool | None]:
        """True: passed. False: failed. None: not done for the text that is shown."""
        editor = self.window.editor_area.current()
        states = {"Check": None, "Build": None}
        if editor is None:
            return states
        text = editor.text()
        checked = editor.checked
        if checked and not checked.failure and (checked.path, checked.text) == (editor.path, text):
            states["Check"] = not checked.problems
        path, built_text, passed = self.built.get(editor, (None, None, None))
        if (path, built_text) == (editor.path, text):
            states["Build"] = passed
        return states

    def show_steps(self) -> None:
        for step, state in self.step_states().items():
            self.window.status_line.set_step(step, state)

    # Building

    def build(self, then_run: bool = False) -> None:
        window = self.window
        run = window.run_control
        editor = window.editor_area.current()
        if editor is None:
            window.status_bar.set_note("Open a file to build it")
            return
        if run.runner.is_running():
            window.status_bar.set_note("A program is already running. Press Stop first.")
            return
        for tool in ("ramen", "boxobox"):
            if problem := window.tools.problem(tool):
                window.show_error(problem)
                return
        unsaved = editor.path is None or editor.is_modified() or not editor.path.is_file()
        if unsaved and not window.save_editor(editor):
            window.status_bar.set_note("Not built: the file was not saved")
            return
        if editor.path.suffix != ".rmn":
            window.status_bar.set_note("Only .rmn files can be built")
            return
        if editor.changed_on_disk():
            window.status_bar.set_note("Not built: the file changed on disk. Save it first.")
            return
        job = Job(editor, editor.path, editor.text(), editor.document().revision(),
                  then_run, QElapsedTimer())
        job.clock.start()
        self.built.pop(editor, None)
        self.show_steps()
        window.problems.set_run_errors([])
        window.set_panel(window.output_panel, True)
        window.output_panel.message(f"$ ramen check --native {job.source.name}")
        run.show_result("Building…")
        run.launch(
            window.tools.path("ramen"), ["check", "--native", str(job.source), "--json"],
            job.source.parent, lambda result: self._checked(job, result),
            takes_input=False, report=False, hold_out=True,
        )

    def _checked(self, job: Job, result: Result) -> None:
        if self._ended_early(job, result, "ramen"):
            return
        panel = self.window.output_panel
        answer = native_answer(result.out)
        if answer is None:
            panel.message(NO_ANSWER, theme.RED)
            self._failed(job, "Build failed: ramen gave no answer")
            return
        if isinstance(answer, dict):  # the file has errors
            self._set_checked(job, [problem_from(e) for e in answer["errors"]])
            self.window.run_control.show_errors(answer["errors"])
            self._failed(job, "Build failed: the file has errors")
            return
        self._set_checked(job, [])
        others = [f for f in answer if not f["compilable"]]
        # boxobox builds what main needs. A main that needs one of the others
        # is itself not compilable.
        if any(f["function"] == "main" for f in others):
            panel.message("This file cannot be compiled:", theme.RED)
            for function in others:
                self._show_reasons(job, function)
            panel.message("Run still works: it uses ramen run.")
            self._failed(job, "Build failed: cannot be compiled")
            return
        if others:
            names = ", ".join(f["function"] for f in others)
            panel.message(f"Not compiled, and not needed by main: {names}")
        self._compile(job)

    def _show_reasons(self, job: Job, function: dict) -> None:
        for reason in function["reasons"]:
            if not isinstance(reason, dict):
                continue
            problem = problem_from({**reason, "file": str(job.source)})
            where = f"line {problem.line}"
            text = f"  {function['function']}, {where}, column {problem.column}: {problem.message}"
            link = problem if problem.line else None
            self.window.output_panel.message(text, theme.TEXT, link, where)

    def _compile(self, job: Job) -> None:
        window = self.window
        out = output_path(job.source)
        try:
            out.parent.mkdir(exist_ok=True)  # boxobox crashes without it
        except OSError as error:
            window.output_panel.message(f"Cannot make {out.parent}: {error.strerror}", theme.RED)
            self._failed(job, "Build failed: no build folder")
            return
        args = ["build", str(job.source), "-o", str(out)]
        if limit := window.memory_limit:
            args += ["--memory-limit", str(limit)]
        shown = f"$ boxobox build {job.source.name} -o build/{out.name}"
        window.output_panel.message(shown + (f" --memory-limit {limit}" if limit else ""))
        window.run_control.launch(
            window.tools.path("boxobox"), args, job.source.parent,
            lambda result: self._compiled(job, out, result),
            takes_input=False, report=False, hold_err=True,
        )

    def _compiled(self, job: Job, out: Path, result: Result) -> None:
        if self._ended_early(job, result, "boxobox"):
            return
        passed = result.exit_code == 0 and not result.crashed
        self._show_stderr(job, result, theme.MUTED if passed else theme.RED)
        if not passed:
            self._failed(job, "Build failed")
            return
        took = f"{job.clock.elapsed() / 1000:.2f} s"
        self._set_built(job, True)
        self.window.output_panel.message(f"Built in {took}.")
        self.window.run_control.show_result(f"Built in {took}")
        if job.then_run:
            self._run(job, out)

    def _run(self, job: Job, out: Path) -> None:
        window = self.window
        window.output_panel.message(f"$ build/{out.name}")
        window.output_panel.message(HELD_BACK)
        window.run_control.show_result("Running…")
        window.run_control.launch(
            out, [], job.source.parent, lambda result: self._ran(job, result),
            takes_input=False, report=False, hold_err=True,
        )

    def _ran(self, job: Job, result: Result) -> None:
        panel = self.window.output_panel
        show = self.window.run_control.show_result
        took = f"{result.seconds:.2f} s"
        if result.start_error:
            panel.message(f"Could not start the program: {result.start_error}", theme.RED)
            show("Run failed: the program did not start")
        elif result.stopped:
            panel.message("Stopped. Output the program had not shown yet is lost.")
            show(f"Stopped after {took}")
        elif result.crashed:
            self._show_stderr(job, result, theme.RED)
            panel.message("The program crashed.", theme.RED)
            show("Run failed: the program crashed")
        elif result.exit_code == 0:
            self._show_stderr(job, result, theme.TEXT)
            panel.message(f"Finished in {took}.")
            show(f"Run OK in {took}")
        elif error := self._show_stderr(job, result, theme.RED):
            self.window.problems.set_run_errors([error])
            show(f"Run failed: {error['type']} on line {error['line']}")
        else:
            panel.message(f"The program ended with exit code {result.exit_code}.")
            show(f"Run ended with code {result.exit_code}")

    # Helpers

    def _show_stderr(self, job: Job, result: Result, color: str) -> dict | None:
        """Show what the tool printed, with "line N" clickable. Returns the error in it."""
        text = result.err.rstrip("\n")
        if not text:
            return None
        error = error_in_text(text, job.source.parent)
        link = problem_from(error) if error and error["file"] else None
        linked = f"line {link.line}" if link else ""
        self.window.output_panel.message(text, color, link, linked)
        return error

    def _ended_early(self, job: Job, result: Result, tool: str) -> bool:
        """A step that did not start, or that the user stopped: nothing passed or failed."""
        panel = self.window.output_panel
        if result.start_error:
            panel.message(f"Could not start {tool}: {result.start_error}", theme.RED)
            self.window.run_control.show_result(f"Build failed: {tool} did not start")
        elif result.stopped:
            panel.message("Stopped.")
            self.window.run_control.show_result("Build stopped")
        else:
            return False
        return True

    def _unchanged(self, job: Job) -> bool:
        """The answer is about the text that is still in the editor, never edited since."""
        editor = job.editor
        return (editor in self.window.editor_area.editors() and editor.path == job.source
                and editor.document().revision() == job.revision)

    def _set_checked(self, job: Job, problems: list[Problem]) -> None:
        if self._unchanged(job):
            job.editor.checked = Checked(job.source, job.text, problems)
            job.editor.marked = None
            self.window.problems.refresh()

    def _set_built(self, job: Job, passed: bool) -> None:
        if self._unchanged(job):
            self.built[job.editor] = (job.source, job.text, passed)
        self.show_steps()

    def _failed(self, job: Job, summary: str) -> None:
        self._set_built(job, False)
        self.window.run_control.show_result(summary)
