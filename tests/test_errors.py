"""Errors and Problems, with the real `ramen check` and `ramen run`."""

import shutil
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor

from studio.editor.code_editor import tip, underline_span, utf16_offset
from studio.tools.checker import NO_ANSWER, Problem

EXAMPLES = Path(__file__).parent / "examples"
LIMIT = 60_000  # ms


@pytest.fixture
def open_example(make_window, tmp_path):
    window = make_window()

    def open_(name, *also):
        for other in (name, *also):
            shutil.copy(EXAMPLES / other, tmp_path / other)
        assert window.open_path(tmp_path / name)
        return window, window.editor_area.current()

    yield open_
    window.problems.checker.shutdown()  # even when a test failed
    window.run_control.runner.shutdown()


def checked(window, qtbot):
    """Wait for the check that is waiting or running."""
    qtbot.waitUntil(lambda: not window.problems.checker.busy(), timeout=LIMIT)


def underlined(editor):
    return [cursor.selectedText() for cursor, _ in editor.marks]


def rows(window):
    return [(r.where.text(), r.message.text()) for r in window.right_panel.problem_list.rows]


def write(editor, text):
    cursor = editor.textCursor()
    cursor.select(QTextCursor.SelectionType.Document)
    cursor.insertText(text)


def run(window, qtbot):
    window.run_button.click()
    qtbot.waitUntil(lambda: not window.run_control.runner.is_running(), timeout=LIMIT)
    checked(window, qtbot)


# Columns


def test_columns_count_an_emoji_as_one_for_ramen_and_two_for_qt():
    line = 'x("😀é", yz)'
    assert utf16_offset(line, 1) == 0
    assert utf16_offset(line, 4) == 3  # the emoji itself
    assert utf16_offset(line, 5) == 5  # after it
    assert utf16_offset(line, 99) == len(line) + 1  # past the end
    assert underline_span(line, 9) == (9, 11)  # "yz"
    assert underline_span(line, 4) == (3, 5)  # all of the emoji
    assert underline_span("if x", 5) == (3, 4)  # past the end: the last one
    assert underline_span("", 1) == (0, 0)


def test_hover_text_is_not_read_as_html():
    text = tip([Problem("TypeError", "got <int> & more", "Do this.")])
    assert "TypeError: got &lt;int&gt; &amp; more\nFix: Do this." in text


# Check


def test_several_errors_are_listed_and_underlined(open_example, qtbot):
    window, editor = open_example("type_errors.rmn")
    checked(window, qtbot)
    assert window.status_bar.problems.text() == "3 errors"
    assert window.right_panel.problem_list.count.text() == "3"
    assert [where for where, _ in rows(window)] == [
        "line 2, column 5", "line 6, column 5", "line 7, column 17"
    ]
    assert rows(window)[0][1] == "TypeError: this function must return str, not int"
    assert underlined(editor) == ["return", "name", "missing"]  # not moved by the emoji
    assert len(editor.extraSelections()) == 3
    assert [c.blockNumber() for c, _ in editor.marks] == [1, 5, 6]


def test_a_click_on_a_problem_jumps_to_it(open_example, qtbot):
    window, editor = open_example("type_errors.rmn")
    checked(window, qtbot)
    qtbot.mouseClick(window.right_panel.problem_list.rows[2], Qt.MouseButton.LeftButton)
    cursor = editor.textCursor()
    assert (cursor.blockNumber(), cursor.positionInBlock()) == (6, 17)  # Qt's units
    assert cursor.block().text()[16:] == "missing)"
    qtbot.keyClick(window.right_panel.problem_list.rows[0], Qt.Key.Key_Return)
    assert editor.textCursor().blockNumber() == 1


def test_hover_finds_the_problem_under_the_pointer(open_example, qtbot):
    window, editor = open_example("type_errors.rmn")
    checked(window, qtbot)
    cursor, problem = editor.marks[2]
    middle = QTextCursor(cursor)
    middle.setPosition(cursor.selectionStart() + 2)
    assert editor.problems_at(editor.cursorRect(middle).center()) == [problem]
    middle.setPosition(0)
    assert editor.problems_at(editor.cursorRect(middle).center()) == []
    assert problem.fix and problem.fix.split("'")[0] in tip([problem])


def test_fixing_and_saving_clears_the_errors(open_example, qtbot):
    window, editor = open_example("type_errors.rmn")
    checked(window, qtbot)
    write(editor, 'fn main() -> None:\n    print("😀é")\n')
    qtbot.waitUntil(lambda: not editor.is_modified(), timeout=LIMIT)  # auto save
    checked(window, qtbot)
    assert window.status_bar.problems.text() == "0 errors"
    assert rows(window) == [] and editor.marks == [] and editor.extraSelections() == []
    assert window.right_panel.problem_list.count.text() == "0"


def test_underlines_move_with_the_text_until_the_next_check(open_example, qtbot):
    window, editor = open_example("type_errors.rmn")
    checked(window, qtbot)
    window.actions_by_id["file.auto_save"].setChecked(False)
    QTextCursor(editor.document()).insertText("# one more line\n")
    window.problems.refresh()
    assert underlined(editor) == ["return", "name", "missing"]
    window.save_current()
    assert underlined(editor) == ["return", "name", "missing"]  # before the answer too
    checked(window, qtbot)
    assert [where for where, _ in rows(window)][0] == "line 3, column 5"
    assert underlined(editor) == ["return", "name", "missing"]


def test_an_answer_about_old_text_is_ignored(open_example, qtbot):
    window, editor = open_example("type_errors.rmn")
    window.actions_by_id["file.auto_save"].setChecked(False)
    assert window.problems.checker.busy()
    write(editor, "print(1)\n")  # before the answer is there
    checked(window, qtbot)
    assert editor.marks == []
    assert window.status_bar.problems.text() == "Not checked"


def test_a_new_check_cancels_the_running_one(open_example, qtbot):
    window, editor = open_example("type_errors.rmn")
    checker = window.problems.checker
    answers = []
    checker.finished.connect(lambda *answer: answers.append(answer))
    window.problems.check(editor, wait=0)
    qtbot.waitUntil(lambda: checker.runner is not None)
    first = checker.runner
    window.problems.check(editor, wait=0)
    assert checker.runner is not first
    checked(window, qtbot)
    qtbot.waitUntil(lambda: first.process is None, timeout=LIMIT)
    assert len(answers) == 1


def test_menu_item_saves_first_and_checks(open_example, qtbot):
    window, editor = open_example("hello.rmn")
    checked(window, qtbot)
    window.actions_by_id["file.auto_save"].setChecked(False)
    write(editor, "fn f() -> str:\n    return 1\n")
    window.right_panel.hide()
    window.actions_by_id["run.check"].trigger()
    assert not editor.is_modified() and not window.right_panel.isHidden()
    checked(window, qtbot)
    assert window.status_bar.problems.text() == "1 error"


def test_each_tab_shows_its_own_errors(open_example, qtbot):
    window, first = open_example("type_errors.rmn", "hello.rmn")
    checked(window, qtbot)
    window.open_path(first.path.with_name("hello.rmn"))
    checked(window, qtbot)
    assert window.status_bar.problems.text() == "0 errors"
    window.editor_area.show_editor(first)
    assert window.status_bar.problems.text() == "3 errors"
    assert not window.problems.checker.busy()  # nothing changed: no new check


def test_other_files_are_not_checked(make_window, tmp_path):
    window = make_window()
    (tmp_path / "notes.md").write_text("return )\n")
    window.open_path(tmp_path / "notes.md")
    assert not window.problems.checker.busy()
    window.actions_by_id["run.check"].trigger()
    assert window.status_bar.note.text() == "Only .rmn files are checked"
    assert window.status_bar.problems.text() == "Not checked"


@pytest.mark.parametrize("answer", ["", "not json", '{"ok": tru', '{"ok": false, "errors": []}'])
def test_a_broken_or_empty_answer(make_window, tmp_path, qtbot, answer):
    fake = tmp_path / "ramen"
    fake.write_text(f"#!/bin/sh\nprintf '%s' '{answer}'\n")
    fake.chmod(0o755)
    window = make_window()
    window.tools.set_path("ramen", str(fake))
    (tmp_path / "a.rmn").write_text("print(1)\n")
    window.open_path(tmp_path / "a.rmn")
    checked(window, qtbot)
    assert window.right_panel.problem_list.failure.text() == NO_ANSWER
    assert window.status_bar.note.text() == NO_ANSWER
    assert window.status_bar.problems.text() == "Not checked"


def test_missing_ramen(make_window, tmp_path):
    window = make_window()
    window.tools.set_path("ramen", str(tmp_path / "nothing"))
    (tmp_path / "a.rmn").write_text("print(1)\n")
    window.open_path(tmp_path / "a.rmn")
    assert not window.problems.checker.busy() and window.errors == []  # no box on its own
    assert "ramen was not found" in window.right_panel.problem_list.failure.text()
    window.actions_by_id["run.check"].trigger()
    assert "ramen was not found" in window.errors[0]


# Run


def click_line_in_output(window, qtbot, words):
    text = window.output_panel.text
    cursor = text.document().find(words)
    assert not cursor.isNull()
    cursor.setPosition(cursor.selectionStart() + 2)
    text.setTextCursor(QTextCursor(cursor.block()))  # scrolls to it, selects nothing
    point = text.cursorRect(cursor).center()
    assert text.anchorAt(point)
    qtbot.mouseClick(text.viewport(), Qt.MouseButton.LeftButton, pos=point)


def test_runtime_error_is_listed_and_line_is_clickable(open_example, qtbot):
    window, editor = open_example("runtime_error.rmn")
    checked(window, qtbot)
    assert window.status_bar.problems.text() == "0 errors"
    run(window, qtbot)
    assert window.status_bar.problems.text() == "1 error"
    assert rows(window)[0][0] == "line 2, column 14"
    assert underlined(editor) == ["["]
    editor.go_to_line(1)
    click_line_in_output(window, qtbot, "line 2")
    cursor = editor.textCursor()
    assert (cursor.blockNumber(), cursor.positionInBlock()) == (1, 13)


def test_runtime_error_in_an_imported_file(open_example, qtbot):
    window, editor = open_example("uses_helper.rmn", "helper_get.rmn")
    run(window, qtbot)
    assert rows(window)[0][0] == "helper_get.rmn, line 2, column 14"
    assert editor.marks == []  # not an error of this file
    click_line_in_output(window, qtbot, "line 2")
    helper = window.editor_area.current()
    assert helper.path.name == "helper_get.rmn"
    assert (helper.textCursor().blockNumber(), helper.textCursor().positionInBlock()) == (1, 13)
    assert underlined(helper) == ["["]
    checked(window, qtbot)
    assert window.status_bar.problems.text() == "1 error"  # its check passes; the run did not


def test_saving_a_change_clears_the_runtime_error(open_example, qtbot):
    window, editor = open_example("runtime_error.rmn")
    run(window, qtbot)
    window.save_current()  # nothing changed: the error stays
    checked(window, qtbot)
    assert window.status_bar.problems.text() == "1 error"
    write(editor, "print(1)\n")
    window.save_current()
    checked(window, qtbot)
    assert window.status_bar.problems.text() == "0 errors" and editor.marks == []


def test_an_error_found_by_check_and_run_is_listed_once(open_example, qtbot):
    window, _ = open_example("syntax_error.rmn")
    checked(window, qtbot)
    run(window, qtbot)
    assert window.status_bar.problems.text() == "1 error"
    assert len(rows(window)) == 1
