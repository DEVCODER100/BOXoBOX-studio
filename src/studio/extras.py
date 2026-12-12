"""Run tests (`ramen test`) and the RAMEN prompt (`ramen repl`)."""

import re
from pathlib import Path

from PySide6.QtCore import QObject

from . import theme
from .tools.runner import Result

SUMMARY = re.compile(r"^(\d+) passed, (\d+) failed", re.MULTILINE)
NONE_FOUND = "No test files found"


class ExtraControl(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.tail = ""  # the end of what `ramen test` printed

    def folder(self) -> Path | None:
        """The opened folder, else the folder of the current file."""
        editor = self.window.editor_area.current()
        if self.window.folder:
            return self.window.folder
        if editor and editor.view:
            return editor.view[1].parent
        return editor.path.parent if editor and editor.path else None

    def _ready(self) -> bool:
        window = self.window
        if window.run_control.runner.is_running():
            window.status_bar.set_note("A program is already running. Press Stop first.")
            return False
        if problem := window.tools.problem("ramen"):
            window.show_error(problem)
            return False
        return True

    # Tests

    def run_tests(self) -> None:
        window = self.window
        folder = self.folder()
        if folder is None:
            window.status_bar.set_note("Open a folder or a file to run tests")
            return
        if not self._ready():
            return
        for editor in window.editor_area.editors():
            if editor.path and editor.is_modified() and editor.path.is_relative_to(folder):
                if not window.save_editor(editor):
                    window.status_bar.set_note("Tests not run: a file was not saved")
                    return
        window.set_panel(window.output_panel, True)
        window.output_panel.message(f"$ ramen test  (in {folder.name or folder})")
        window.run_control.show_result("Running tests…")
        self.tail = ""
        window.run_control.runner.output.connect(self._keep_tail)
        window.run_control.launch(
            window.tools.path("ramen"), ["test", str(folder)], folder, self._tested,
            takes_input=False, report=False,
        )
        window.run_control.runner.close_input()  # a test that asks for input must not wait

    def _keep_tail(self, text: str) -> None:
        self.tail = (self.tail + text)[-2000:]

    def _tested(self, result: Result) -> None:
        window = self.window
        window.run_control.runner.output.disconnect(self._keep_tail)
        show = window.run_control.show_result
        counts = SUMMARY.findall(self.tail)
        if result.start_error:
            window.output_panel.message(f"Could not start ramen: {result.start_error}", theme.RED)
            show("Tests failed: ramen did not start")
        elif result.stopped:
            window.output_panel.message("Stopped.")
            show("Tests stopped")
        elif counts:
            passed, failed = counts[-1]
            show(f"Tests: {passed} passed, {failed} failed")
        elif NONE_FOUND in self.tail:
            show("No test files (test_*.rmn)")
        else:
            show(f"Tests ended with code {result.exit_code}")

    # The prompt

    def prompt(self) -> None:
        window = self.window
        if not self._ready():
            return
        folder = self.folder() or Path.home()
        window.set_panel(window.output_panel, True)
        window.output_panel.message("$ ramen repl  (type exit, or press Stop, to leave)")
        window.run_control.show_result("RAMEN prompt is open")
        window.run_control.launch(
            window.tools.path("ramen"), ["repl"], folder, self._prompt_closed, report=False
        )
        window.output_panel.input.setFocus()

    def _prompt_closed(self, result: Result) -> None:
        if result.start_error:
            self.window.output_panel.message(
                f"Could not start ramen: {result.start_error}", theme.RED
            )
        else:
            self.window.output_panel.message("RAMEN prompt closed.")
        self.window.run_control.show_result("RAMEN prompt closed")
