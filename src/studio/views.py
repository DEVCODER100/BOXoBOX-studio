"""IR view and C view: read-only tabs made by ramen and boxobox."""

import json
import tempfile
from pathlib import Path

from PySide6.QtCore import QObject

from . import files, theme
from .building import error_in_text, output_path
from .tools.checker import problem_from
from .ir_text import ir_text
from .tools.runner import Result


class ViewControl(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window

    def ir_view(self) -> None:
        window = self.window
        editor = window.ready_file("ramen")
        if editor is None:
            return
        source = editor.path
        window.output_panel.message(f"$ ramen ir {source.name}")
        window.run_control.show_result("Making the IR view…")
        window.run_control.launch(
            window.tools.path("ramen"), ["ir", str(source), "--json"], source.parent,
            lambda result: self._ir_made(source, result),
            takes_input=False, report=False, hold_out=True, hold_err=True,
        )

    def _ir_made(self, source: Path, result: Result) -> None:
        if self._ended_early(result, "IR view", "ramen"):
            return
        data = None
        if result.exit_code == 0:
            try:
                data = json.loads(result.out)
            except (ValueError, RecursionError):
                pass
        if not isinstance(data, dict):
            self._failed("IR view", source, result.err or "ramen gave no answer that can be read.")
            return
        try:
            text = ir_text(data, result.err)
        except (AttributeError, KeyError, TypeError, ValueError, RecursionError):
            self._failed("IR view", source, "ramen's answer could not be read.")
            return
        self._show("IR", source, text)

    def c_view(self) -> None:
        window = self.window
        editor = window.ready_file("ramen", "boxobox")
        if editor is None:
            return
        source = editor.path
        folder = tempfile.TemporaryDirectory(prefix="boxobox-studio-c-")
        out = Path(folder.name) / output_path(source).name
        args = ["build", str(source), "-o", str(out), "--emit-c"]
        if limit := window.memory_limit:
            args += ["--memory-limit", str(limit)]
        window.output_panel.message(f"$ boxobox build {source.name} --emit-c (in a temporary folder)")
        window.run_control.show_result("Making the C view…")
        window.run_control.launch(
            window.tools.path("boxobox"), args, source.parent,
            lambda result: self._c_made(source, folder, out.with_suffix(".c"), result),
            takes_input=False, report=False, hold_err=True,
        )

    def _c_made(self, source: Path, folder, c_file: Path, result: Result) -> None:
        with folder:  # removed afterwards
            if self._ended_early(result, "C view", "boxobox"):
                return
            if result.exit_code != 0 or result.crashed:
                self._failed("C view", source, result.err or "boxobox failed.")
                return
            try:
                code = files.read(c_file).text
            except files.FileError as error:
                self._failed("C view", source, str(error))
                return
        self._show("C", source, code)

    def _show(self, kind: str, source: Path, text: str) -> None:
        self.window.editor_area.open_view(
            (kind, source), f"{kind}: {source.name}", kind, text
        )
        self.window.run_control.show_result(f"{kind} view ready")

    def _failed(self, what: str, source: Path, text: str) -> None:
        window = self.window
        text = text.rstrip("\n")
        error = error_in_text(text, source.parent)
        link = problem_from(error) if error and error["file"] else None
        window.set_panel(window.output_panel, True)
        window.output_panel.message(text, theme.RED, link, f"line {link.line}" if link else "")
        window.run_control.show_result(f"{what} failed")

    def _ended_early(self, result: Result, what: str, tool: str) -> bool:
        if result.start_error:
            self.window.output_panel.message(
                f"Could not start {tool}: {result.start_error}", theme.RED
            )
            self.window.run_control.show_result(f"{what} failed: {tool} did not start")
        elif result.stopped:
            self.window.output_panel.message("Stopped.")
            self.window.run_control.show_result(f"{what} stopped")
        else:
            return False
        return True
