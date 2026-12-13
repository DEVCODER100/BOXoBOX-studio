"""Run and Stop, with the real ramen command on the programs in conftest.py."""

import shutil
import subprocess
import time

import pytest
from PySide6.QtCore import Qt, QTimer

from studio.panels.output_panel import MAX_LINE, MAX_LINES
from studio.running import error_text

LIMIT = 60_000  # ms; no run here needs more than a few seconds


@pytest.fixture
def open_example(make_window, tmp_path, examples):
    window = make_window()

    def open_(name):
        path = tmp_path / name
        shutil.copy(examples / name, path)
        assert window.open_path(path)
        return window, window.editor_area.current()

    yield open_
    window.run_control.runner.shutdown()  # even when a test failed


def output(window):
    window.output_panel.flush()
    return window.output_panel.text.toPlainText()


def finish(window, qtbot):
    qtbot.waitUntil(lambda: not window.run_control.runner.is_running(), timeout=LIMIT)
    return output(window)


def run(window, qtbot):
    window.run_button.click()
    return finish(window, qtbot)


def test_success(open_example, qtbot):
    window, _ = open_example("hello.rmn")
    text = run(window, qtbot)
    assert "$ ramen run hello.rmn\nhello\nhéllo 🍜\nFinished in " in text
    assert '{"ok"' not in text
    assert window.status_bar.result.text().startswith("Run OK in ")
    assert window.status_line.summary.text() == window.status_bar.result.text()
    assert not window.stop_button.isEnabled()
    assert window.output_panel.input_row.isHidden()


def test_ctrl_f5_and_run_current_file_run_too(open_example, qtbot):
    window, _ = open_example("hello.rmn")
    qtbot.keyClick(window.editor_area.current(), Qt.Key.Key_F5, Qt.KeyboardModifier.ControlModifier)
    finish(window, qtbot)
    window.actions_by_id["terminal.run_current"].trigger()
    assert finish(window, qtbot).count("Finished in ") == 2


def test_runtime_error(open_example, qtbot):
    window, _ = open_example("runtime_error.rmn")
    text = run(window, qtbot)
    assert "before\nRuntimeError: index 5 is out of range (length is 2)\n" in text
    assert "--> runtime_error.rmn, line 2, column 14 (in get)\nFix: Use an index" in text
    assert window.status_bar.result.text() == "Run failed: RuntimeError on line 2"


def test_syntax_error(open_example, qtbot):
    window, _ = open_example("syntax_error.rmn")
    text = run(window, qtbot)
    assert "SyntaxError: expected ':'" in text and "line 2, column 8" in text
    assert window.status_bar.result.text() == "Run failed: SyntaxError on line 2"


def test_program_reading_input(open_example, qtbot):
    window, _ = open_example("input.rmn")
    window.run_button.click()
    qtbot.waitUntil(lambda: "Name? " in output(window), timeout=LIMIT)  # shown before the answer
    assert window.output_panel.input_row.isVisible() and window.stop_button.isEnabled()
    window.output_panel.input.insert("Zoë")  # keyClicks cannot type ë
    qtbot.keyClick(window.output_panel.input, Qt.Key.Key_Return)
    assert "Name? Zoë\nHi Zoë\n" in finish(window, qtbot)


def test_end_of_input(open_example, qtbot):
    window, _ = open_example("input.rmn")
    window.run_button.click()
    qtbot.waitUntil(lambda: "Name? " in output(window), timeout=LIMIT)
    window.output_panel.end_button.click()
    assert "input() reached the end of the input" in finish(window, qtbot)


def test_stop_ends_an_endless_loop(open_example, qtbot):
    window, _ = open_example("endless.rmn")
    window.run_button.click()
    qtbot.waitUntil(lambda: "start" in output(window), timeout=LIMIT)  # live, not at the end
    window.run_button.click()  # a second Run does not start another one
    assert "already running" in window.status_bar.note.text()
    window.stop_button.click()
    assert "start\nStopped." in finish(window, qtbot)
    assert window.status_bar.result.text().startswith("Stopped after ")
    assert not window.stop_button.isEnabled()


def test_huge_output(open_example, qtbot):
    window, _ = open_example("huge.rmn")
    text = run(window, qtbot)
    assert "199999\ndone\nFinished in " in text
    assert window.output_panel.text.blockCount() <= MAX_LINES


def test_endless_output_does_not_freeze_the_window(open_example, qtbot):
    window, _ = open_example("endless_output.rmn")
    ticks = [time.monotonic()]
    timer = QTimer()
    timer.timeout.connect(lambda: ticks.append(time.monotonic()))
    timer.start(20)
    window.run_button.click()
    qtbot.wait(3000)
    window.stop_button.click()
    text = finish(window, qtbot)
    timer.stop()
    assert max(b - a for a, b in zip(ticks, ticks[1:])) < 1.0
    assert "spam spam spam" in text and text.rstrip().endswith("Stopped.")
    assert window.output_panel.text.blockCount() <= MAX_LINES


def test_very_long_lines_are_cut(window):
    panel = window.output_panel
    for _ in range(3):
        panel.write("x" * MAX_LINE)
        panel.flush()
    document = panel.text.document()
    assert [len(b) for b in panel.text.toPlainText().split("\n")] == [MAX_LINE] * 3
    assert document.blockCount() == 3


def test_clear(open_example, qtbot):
    window, _ = open_example("hello.rmn")
    run(window, qtbot)
    window.output_panel.clear_button.click()
    assert output(window) == ""
    run(window, qtbot)
    window.actions_by_id["terminal.clear"].trigger()
    assert output(window) == ""


def test_run_saves_first(open_example, qtbot):
    window, editor = open_example("hello.rmn")
    window.actions_by_id["file.auto_save"].setChecked(False)
    editor.setPlainText('print("changed")\n')
    editor.document().setModified(True)
    assert "changed\n" in run(window, qtbot)
    assert editor.path.read_text() == 'print("changed")\n' and not editor.is_modified()


def test_a_file_that_is_not_saved_is_not_run(make_window):
    window = make_window()
    window.run_button.click()
    assert window.status_bar.note.text() == "Open a file to run it"
    window.actions_by_id["file.new"].trigger()
    window.run_button.click()  # "Save as" is cancelled
    assert not window.run_control.runner.is_running()
    assert window.status_bar.note.text() == "Not run: the file was not saved"


def test_closing_the_window_ends_the_program(open_example, qtbot):
    window, _ = open_example("endless.rmn")
    window.run_button.click()
    qtbot.waitUntil(lambda: "start" in output(window), timeout=LIMIT)
    window.close()
    assert not window.run_control.runner.is_running()


def test_missing_ramen(open_example, tmp_path):
    window, _ = open_example("hello.rmn")
    window.tools.set_path("ramen", str(tmp_path / "nothing"))
    window.run_button.click()
    assert "ramen was not found at" in window.errors[-1] and "Tool paths" in window.errors[-1]
    assert not window.run_control.runner.is_running()
    window.check_tools()
    assert window.status_bar.note.text().startswith("ramen was not found")


def test_about_shows_the_ramen_version(window, qtbot):
    window.actions_by_id["more.about"].trigger()
    # Whatever version is installed: ask it the same way a terminal would.
    version = subprocess.run([window.tools.path("ramen"), "--version"],
                             capture_output=True, text=True, check=True).stdout.strip()
    assert version.startswith("RAMEN ")
    qtbot.waitUntil(lambda: version in window.about_box.text().splitlines(), timeout=LIMIT)
    assert "BOXoBOX Studio 0.1.0" in window.about_box.text()
    window.about_box.close()


def test_tool_paths_dialog(window, tmp_path):
    from studio.about import ToolPathsDialog

    dialog = ToolPathsDialog(window.tools, window)
    dialog.fields["ramen"].setText(str(tmp_path / "other"))
    dialog.accept()
    assert window.tools.path("ramen") == tmp_path / "other"


def test_error_without_a_place():
    error = {"type": "FileError", "message": "cannot read", "line": None, "column": None, "file": None}
    assert error_text(error) == "FileError: cannot read"


def test_a_file_changed_outside_is_not_run_behind_your_back(open_example, qtbot):
    window, editor = open_example("hello.rmn")
    editor.path.write_text('print("other text")\n', "utf-8")
    window.run_button.click()
    assert not window.run_control.runner.is_running()
    assert "changed on disk" in window.status_bar.note.text()
    assert "ramen run" not in output(window)
