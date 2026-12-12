"""Format file, Run tests and the RAMEN prompt, with the real ramen."""

from pathlib import Path

import pytest

LIMIT = 60_000  # ms
MESSY = 'let  title="🍜"   # a comment\nfn  add( a:int,b:int )->int:\n  return a+b\nprint(title,add(1,2))\n'
TIDY = 'let title = "🍜"  # a comment\nfn add(a: int, b: int) -> int:\n    return a + b\nprint(title, add(1, 2))\n'


@pytest.fixture
def window(make_window):
    return make_window()


def open_text(window, path, text):
    path.write_text(text, "utf-8")
    assert window.open_path(path)
    return window.editor_area.current()


def format_file(window, qtbot):
    window.actions_by_id["edit.format"].trigger()
    qtbot.waitUntil(lambda: not window.formatter.busy(), timeout=LIMIT)


def output(window):
    window.output_panel.flush()
    return window.output_panel.text.toPlainText()


def wait_for_end(window, qtbot):
    qtbot.waitUntil(lambda: not window.run_control.runner.is_running(), timeout=LIMIT)


def test_format_is_one_undo_step_and_leaves_the_file_alone(window, qtbot, tmp_path):
    window.actions_by_id["file.auto_save"].setChecked(False)
    editor = open_text(window, tmp_path / "a.rmn", "print(0)\n")
    editor.setPlainText("x")  # something to keep in the undo history
    editor.selectAll()
    editor.insertPlainText(MESSY)
    editor.go_to_line(3)

    format_file(window, qtbot)
    assert editor.text() == TIDY
    assert editor.textCursor().blockNumber() == 2
    assert editor.is_modified()
    assert (tmp_path / "a.rmn").read_text("utf-8") == "print(0)\n"
    editor.undo()
    assert editor.text() == MESSY
    editor.undo()
    assert editor.text() == "x"
    editor.redo()
    editor.redo()
    assert editor.text() == TIDY

    format_file(window, qtbot)
    assert window.status_bar.note.text() == "Already formatted"


def test_format_then_auto_save(window, qtbot, tmp_path):
    path = tmp_path / "a.rmn"
    editor = open_text(window, path, MESSY)
    format_file(window, qtbot)
    qtbot.waitUntil(lambda: path.read_text("utf-8") == TIDY, timeout=LIMIT)
    assert not editor.is_modified()


def test_format_refuses_a_file_with_a_syntax_error(window, qtbot, tmp_path):
    text = 'print( "before" )\nif True\n    print("x")\n'
    editor = open_text(window, tmp_path / "bad.rmn", text)
    format_file(window, qtbot)
    assert editor.text() == text and not editor.is_modified()
    assert window.status_bar.note.text() == "Not formatted: fix the syntax error first"
    assert "bad.rmn, line 2" in output(window)
    assert window.output_panel.links[-1].file == tmp_path / "bad.rmn"


def test_format_works_on_a_new_file_and_with_type_errors(window, qtbot):
    editor = window.editor_area.new_file()
    editor.setPlainText('let  n:int="no"\n')
    format_file(window, qtbot)
    assert editor.text() == 'let n: int = "no"\n'


def test_format_does_not_overwrite_text_typed_meanwhile(window, qtbot, tmp_path):
    editor = open_text(window, tmp_path / "a.rmn", MESSY)
    window.actions_by_id["edit.format"].trigger()
    editor.insertPlainText("# new\n")
    qtbot.waitUntil(lambda: not window.formatter.busy(), timeout=LIMIT)
    assert editor.text() == "# new\n" + MESSY


def test_run_tests(window, qtbot, tmp_path):
    (tmp_path / "test_good.rmn").write_text("assert 1 == 1\n", "utf-8")
    (tmp_path / "sub").mkdir()
    bad = tmp_path / "sub" / "test_bad.rmn"
    window.open_folder(tmp_path)
    editor = open_text(window, bad, "assert 1 == 1\n")
    editor.setPlainText('assert 1 == 2, "wrong sum"\n')  # not saved yet
    editor.document().setModified(True)
    window.actions_by_id["run.tests"].trigger()
    wait_for_end(window, qtbot)
    assert "PASS  test_good.rmn" in output(window) and "wrong sum" in output(window)
    assert window.status_bar.result.text() == "Tests: 1 passed, 1 failed"


def test_run_tests_with_no_test_files(window, qtbot, tmp_path):
    window.open_folder(tmp_path)
    window.actions_by_id["run.tests"].trigger()
    wait_for_end(window, qtbot)
    assert window.status_bar.result.text() == "No test files (test_*.rmn)"


def test_a_test_that_asks_for_input_does_not_wait(window, qtbot, tmp_path):
    (tmp_path / "test_ask.rmn").write_text("let x = input()\n", "utf-8")
    window.open_folder(tmp_path)
    window.actions_by_id["run.tests"].trigger()
    wait_for_end(window, qtbot)
    assert window.status_bar.result.text() == "Tests: 0 passed, 1 failed"


def test_the_ramen_prompt(window, qtbot):
    window.actions_by_id["terminal.prompt"].trigger()
    panel = window.output_panel
    assert panel.input_row.isVisible()
    qtbot.waitUntil(lambda: "ramen>" in output(window), timeout=LIMIT)
    panel.input.setText("let x = 6 * 7")
    panel.input.returnPressed.emit()
    panel.input.setText("x")
    panel.input.returnPressed.emit()
    qtbot.waitUntil(lambda: "42" in output(window), timeout=LIMIT)
    window.actions_by_id["terminal.prompt"].trigger()
    assert window.status_bar.note.text() == "A program is already running. Press Stop first."
    panel.input.setText("exit")
    panel.input.returnPressed.emit()
    wait_for_end(window, qtbot)
    assert "RAMEN prompt closed." in output(window)
    assert not panel.input_row.isVisible()


def test_stop_closes_the_prompt(window, qtbot):
    window.actions_by_id["terminal.prompt"].trigger()
    window.stop_button.click()
    wait_for_end(window, qtbot)
    assert window.status_bar.result.text() == "RAMEN prompt closed"
