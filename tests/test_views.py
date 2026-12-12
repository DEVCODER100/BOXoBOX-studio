"""IR view and C view, with the real ramen and boxobox."""

import shutil
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).parent / "examples"
LIMIT = 120_000  # ms


@pytest.fixture
def open_example(make_window, tmp_path, qtbot):
    window = make_window()

    def open_copy(name):
        path = tmp_path / name
        shutil.copy(EXAMPLES / name, path)
        assert window.open_path(path)
        return window, path

    return open_copy


def make_view(window, qtbot, action):
    window.actions_by_id[action].trigger()
    qtbot.waitUntil(lambda: not window.run_control.runner.is_running(), timeout=LIMIT)
    return window.editor_area.current()


def output(window):
    window.output_panel.flush()
    return window.output_panel.text.toPlainText()


def test_ir_view(open_example, qtbot):
    window, path = open_example("shapes.rmn")
    source = window.editor_area.current()
    view = make_view(window, qtbot, "view.ir")
    assert window.editor_area.name_of(view) == "IR: shapes.rmn"
    text = view.text()
    assert "fn total(numbers: list<i64>) -> i64" in text
    assert "fn main() -> none" in text or "fn main() -> " in text
    assert "  entry:" in text and "# line 4" in text
    assert "not lowered: greet" in text
    assert view.isReadOnly() and not view.is_modified()
    assert window.status_bar.language.text() == "IR"
    qtbot.keyClicks(view, "x")
    assert view.text() == text

    # Asking again renews the same tab.
    window.editor_area.show_editor(source)
    assert make_view(window, qtbot, "view.ir") is view
    assert len(window.editor_area.editors()) == 2


def test_c_view(open_example, qtbot):
    window, path = open_example("compiled.rmn")
    view = make_view(window, qtbot, "view.c")
    assert window.editor_area.name_of(view) == "C: compiled.rmn"
    assert "#include" in view.text() and "int main(" in view.text()
    assert view.isReadOnly()
    assert window.status_bar.language.text() == "C"
    assert not (path.parent / "build").exists()  # it went to a temporary folder


def test_a_view_cannot_be_saved_run_built_or_replaced_in(open_example, qtbot):
    window, _ = open_example("shapes.rmn")
    view = make_view(window, qtbot, "view.ir")
    text = view.text()
    for action in ("file.save", "file.save_as", "run.file", "run.build", "run.check", "view.ir"):
        window.status_bar.set_note("")
        window.actions_by_id[action].trigger()
        assert "read-only view" in window.status_bar.note.text(), action
        assert not window.run_control.runner.is_running()
    window.actions_by_id["edit.replace"].trigger()
    bar = window.editor_area.find_bar
    assert not bar.replace_every.isVisible()
    bar.query.setText("fn")
    assert bar.replace_all() == 0
    for action in ("edit.cut", "edit.paste", "edit.undo"):
        window.actions_by_id[action].trigger()
    assert view.text() == text


@pytest.mark.parametrize("action", ["view.ir", "view.c"])
def test_a_file_with_an_error_gets_a_message_and_no_tab(open_example, qtbot, action):
    window, _ = open_example("syntax_error.rmn")
    make_view(window, qtbot, action)
    assert len(window.editor_area.editors()) == 1
    assert "SyntaxError" in output(window) and "line 2" in output(window)
    assert "view failed" in window.status_bar.result.text()


def test_c_view_of_a_file_that_cannot_be_compiled(open_example, qtbot):
    window, _ = open_example("not_compilable.rmn")
    make_view(window, qtbot, "view.c")
    assert len(window.editor_area.editors()) == 1
    assert "BuildError" in output(window) or "Error" in output(window)


def test_without_a_file(window):
    window.actions_by_id["view.ir"].trigger()
    assert window.status_bar.note.text() == "Open a file first"


def test_an_ir_answer_of_the_wrong_shape_is_a_message(make_window, tmp_path, qtbot):
    fake = tmp_path / "ramen"
    fake.write_text("#!/bin/sh\necho '{\"functions\": [1]}'\n", "utf-8")
    fake.chmod(0o755)
    path = tmp_path / "a.rmn"
    path.write_text("print(1)\n", "utf-8")
    window = make_window()
    window.tools.set_path("ramen", str(fake))
    assert window.open_path(path)
    window.actions_by_id["view.ir"].trigger()
    qtbot.waitUntil(lambda: window.status_bar.result.text() == "IR view failed", timeout=20_000)
    window.output_panel.flush()
    assert "could not be read" in window.output_panel.text.toPlainText()
    assert len(window.editor_area.editors()) == 1
