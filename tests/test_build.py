"""Build, with the real ramen and boxobox commands on the files in tests/examples/."""

import shutil
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings

from studio import building

EXAMPLES = Path(__file__).parent / "examples"
LIMIT = 120_000  # ms; a build runs zig


@pytest.fixture
def open_example(make_window, tmp_path):
    window = make_window()

    def open_(name, as_name=None):
        path = tmp_path / (as_name or name)
        shutil.copy(EXAMPLES / name, path)
        assert window.open_path(path)
        return window, window.editor_area.current()

    yield open_
    window.run_control.runner.shutdown()  # even when a test failed


def output(window):
    window.output_panel.flush()
    return window.output_panel.text.toPlainText()


def finish(window, qtbot):
    # A build is several tools one after another: the next starts as one ends.
    qtbot.waitUntil(lambda: not window.run_control.runner.is_running(), timeout=LIMIT)
    return output(window)


def build(window, qtbot, action="run.build"):
    window.actions_by_id[action].trigger()
    return finish(window, qtbot)


def marks(window):
    states = window.build.step_states()
    return states["Check"], states["Build"]


def test_build_and_run_prints_what_ramen_run_prints(open_example, qtbot):
    # A space in the name: arguments must not go through a shell.
    window, editor = open_example("compiled.rmn", "my program.rmn")
    window.run_button.click()
    interpreted = finish(window, qtbot).split("rmn\n", 1)[1].split("Finished in ")[0]
    window.output_panel.clear()

    text = build(window, qtbot, "run.build_run")
    program = building.output_path(editor.path)
    assert program.is_file() and program.parent.name == "build"
    assert "$ ramen check --native my program.rmn\n$ boxobox build " in text
    assert "Built in " in text and f"$ build/{program.name}\n" in text
    compiled = text.split(building.HELD_BACK + "\n")[1].split("Finished in ")[0]
    assert compiled == interpreted == "255\nhéllo 🍜\n"
    assert marks(window) == (True, True)
    assert "✓" in window.status_line.steps["Build"].text()
    assert window.status_bar.result.text().startswith("Run OK in ")


def test_build_alone_does_not_run_and_an_edit_removes_the_ticks(open_example, qtbot):
    window, editor = open_example("compiled.rmn")
    text = build(window, qtbot)
    assert "Built in " in text and "255" not in text
    assert window.status_line.summary.text().startswith("Built in ")
    assert marks(window) == (True, True)
    editor.appendPlainText("# more")
    assert marks(window) == (None, None)
    assert "✓" not in window.status_line.steps["Build"].text()


def test_memory_limit_is_passed_to_boxobox(open_example, make_window, tmp_path, qtbot):
    window, editor = open_example("compiled.rmn")
    editor.selectAll()  # typed, so that Build saves it first
    editor.insertPlainText(
        "fn main() -> None:\n    let mut xs: list[int] = []\n"
        "    for i in range(900000):\n        xs.append(i)\n"
    )
    window.set_memory_limit(4)
    text = build(window, qtbot, "run.build_run")
    assert "-o build/compiled --memory-limit 4\n" in text
    assert "reached its limit of 4 MB" in text

    settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    make_window(settings).set_memory_limit(64)
    assert make_window(settings).memory_limit == 64


def test_not_compilable_lists_the_reasons_and_does_not_build(open_example, qtbot):
    window, editor = open_example("not_compilable.rmn")
    text = build(window, qtbot, "run.build_run")
    assert "count, line 2, column 13: dicts are not supported yet" in text
    assert "main, line 6, column 5: calls `count`, which is not compilable" in text
    assert "boxobox build" not in text
    assert not (editor.path.parent / "build").exists()
    assert marks(window) == (True, False)
    assert "✗" in window.status_line.steps["Build"].text()
    window.output_panel.link_clicked.emit(window.output_panel.links[0])
    assert editor.textCursor().blockNumber() == 1


def test_a_file_with_errors_is_not_built(open_example, qtbot):
    window, editor = open_example("syntax_error.rmn")
    text = build(window, qtbot)
    assert "SyntaxError: expected ':'" in text and "boxobox build" not in text
    assert marks(window) == (False, False)
    assert window.status_bar.result.text() == "Build failed: the file has errors"


def test_a_build_error_of_boxobox_is_shown(open_example, qtbot):
    window, editor = open_example("hello.rmn")  # no fn main
    text = build(window, qtbot)
    assert "BuildError: cannot build: there is no `fn main() -> None:`" in text
    assert marks(window) == (True, False)
    assert window.status_bar.result.text() == "Build failed"


def test_runtime_error_of_a_compiled_program(open_example, qtbot):
    window, editor = open_example("compiled_error.rmn")
    text = build(window, qtbot, "run.build_run")
    after = text.split(building.HELD_BACK + "\n")[1]
    assert after.startswith("before\nTraceback")  # the output first, then the error
    assert "RuntimeError: index 5 is out of range (length is 2)\n" in after
    assert "--> compiled_error.rmn, line 2, column 14 (in get)" in after
    assert "Fix: Use an index from 0 to the length minus one." in after
    assert window.status_bar.result.text() == "Run failed: RuntimeError on line 2"
    assert marks(window) == (True, True)  # the build did pass
    (problem, _), = window.problems.run_problems
    assert (problem.file, problem.line, problem.column) == (editor.path, 2, 14)
    assert window.output_panel.links[-1] == problem


def test_stop_ends_a_compiled_program(open_example, qtbot):
    window, _ = open_example("compiled_endless.rmn")
    window.actions_by_id["run.build_run"].trigger()
    qtbot.waitUntil(lambda: building.HELD_BACK in output(window), timeout=LIMIT)
    assert window.status_bar.result.text() == "Running…"
    assert window.stop_button.isEnabled() and window.output_panel.input_row.isHidden()
    window.actions_by_id["run.build"].trigger()  # one thing at a time
    assert "already running" in window.status_bar.note.text()
    window.stop_button.click()
    assert "Stopped. Output the program had not shown yet is lost." in finish(window, qtbot)
    assert not window.stop_button.isEnabled()


def test_stop_during_a_build(open_example, qtbot):
    window, _ = open_example("compiled.rmn")
    window.actions_by_id["run.build_run"].trigger()
    window.stop_button.click()
    text = finish(window, qtbot)
    assert "Stopped." in text and "boxobox build" not in text
    assert marks(window)[1] is None
    assert window.status_bar.result.text() == "Build stopped"


def test_unreadable_answers_and_text():
    for bad in ("", "nonsense", "{}", '{"ok": false, "errors": []}', '[{"function": 1}]', "[1]"):
        assert building.native_answer(bad) is None
    assert building.native_answer("[]") == []
    assert building.error_in_text("ld: some other failure", Path(".")) is None


def test_output_path_on_each_system():
    source = Path("/x/a.rmn")
    assert building.output_path(source, "linux") == Path("/x/build/a")
    assert building.output_path(source, "win32") == Path("/x/build/a.exe")
