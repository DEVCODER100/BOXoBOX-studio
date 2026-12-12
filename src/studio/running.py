"""Run and Stop: save the file, run it with ramen, show what happens."""

from pathlib import Path

from PySide6.QtCore import QObject

from . import theme
from .tools.checker import problem_from
from .tools.runner import Result, Runner


def error_text(error: dict) -> str:
    """One error of the JSON report, written the way ramen prints it."""
    lines = [f"{error.get('type', 'Error')}: {error.get('message', '')}"]
    if file := error.get("file"):
        where = f"  --> {Path(file).name}"
        if error.get("line") is not None:
            where += f", line {error['line']}"
        if error.get("column") is not None:
            where += f", column {error['column']}"
        if error.get("function") not in (None, "<program>"):
            where += f" (in {error['function']})"
        lines.append(where)
    if error.get("fix"):
        lines.append(f"Fix: {error['fix']}")
    return "\n".join(lines)


class RunControl(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.runner = Runner(self)
        panel = window.output_panel
        self.runner.output.connect(panel.write)
        self.runner.finished.connect(self._finished)
        self._then = None  # takes the Result of what is running
        panel.sent.connect(self.runner.write)
        panel.end_input.connect(self.runner.close_input)
        window.stop_button.clicked.connect(self.stop)

    def run(self) -> None:
        window = self.window
        editor = window.editor_area.current()
        if editor is None:
            window.status_bar.set_note("Open a file to run it")
            return
        if window.file_editor() is None:
            return
        if self.runner.is_running():
            window.status_bar.set_note("A program is already running. Press Stop first.")
            return
        if problem := window.tools.problem("ramen"):
            window.show_error(problem)
            return
        unsaved = editor.path is None or editor.is_modified() or not editor.path.is_file()
        if unsaved and not window.save_editor(editor):
            window.status_bar.set_note("Not run: the file was not saved")
            return
        if editor.changed_on_disk():  # ramen would run other text than the editor shows
            window.status_bar.set_note("Not run: the file changed on disk. Save it first.")
            return
        path = editor.path
        window.problems.set_run_errors([])  # of the run before
        window.set_panel(window.output_panel, True)
        window.output_panel.message(f"$ ramen run {path.name}")
        self.show_result("Running…")
        self.launch(
            window.tools.path("ramen"), ["run", str(path), "--json"], path.parent, self._ran
        )

    def launch(self, program: Path, args: list[str], cwd: Path, then,
               takes_input: bool = True, **how) -> None:
        """Start one tool; `then(result)` is called when it has ended. Stop ends it."""
        self._then = then
        self.window.stop_button.setEnabled(True)
        self.window.output_panel.set_running(takes_input)
        self.runner.start(program, args, cwd=cwd, **how)

    def show_result(self, text: str) -> None:
        self.window.status_bar.set_result(text)
        self.window.status_line.summary.setText(text)  # or it would say "Not run yet"

    def stop(self) -> None:
        self.runner.stop()

    def _finished(self, result: Result) -> None:
        self.window.stop_button.setEnabled(False)
        self.window.output_panel.set_running(False)
        then, self._then = self._then, None
        then(result)

    def _ran(self, result: Result) -> None:
        panel = self.window.output_panel
        show = self.show_result
        took = f"{result.seconds:.2f} s"
        report = result.report
        if result.start_error:
            panel.message(f"Could not start ramen: {result.start_error}", theme.RED)
            show("Run failed: ramen did not start")
        elif result.stopped:
            panel.message("Stopped.")
            show(f"Stopped after {took}")
        elif report is None:
            panel.message(f"ramen ended without a report (exit code {result.exit_code}).", theme.RED)
            show("Run failed: no report")
        elif errors := [e for e in report["errors"] if isinstance(e, dict)]:
            self.show_errors(errors)
            self.window.problems.set_run_errors(errors)
            line = errors[0].get("line")
            show(f"Run failed: {errors[0].get('type', 'Error')}" + (f" on line {line}" if line else ""))
        elif report["ok"]:
            panel.message(f"Finished in {took}.")
            show(f"Run OK in {took}")
        else:  # os.exit(n)
            panel.message(f"The program ended with exit code {result.exit_code}.")
            show(f"Run ended with code {result.exit_code}")

    def show_errors(self, errors: list[dict]) -> None:
        """Errors of a JSON report, in the output, with a clickable "line N"."""
        for error in errors:
            problem = problem_from(error)
            link = problem if problem.file and problem.line else None
            self.window.output_panel.message(
                error_text(error), theme.RED, link, f"line {problem.line}"
            )
