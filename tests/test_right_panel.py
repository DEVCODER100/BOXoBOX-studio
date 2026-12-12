"""The right panel: settings, Variables, Outline, hover types and Compiler boxes."""

import shutil
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings

EXAMPLES = Path(__file__).parent / "examples"
LIMIT = 60_000  # ms


def saved_settings(tmp_path):
    return QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)


def line_heights(editor):
    block = editor.document().firstBlock()
    return (editor.fontInfo().pixelSize(), editor.blockBoundingRect(block).height())


def test_editor_settings_change_the_text(make_window, tmp_path):
    window = make_window()
    editor = window.editor_area.new_file()
    editor.setPlainText("one\ntwo")
    editor.document().setModified(False)
    deck = window.right_panel
    assert (deck.text_size.number.text(), deck.line_gap.number.text()) == ("15", "20")
    assert line_heights(editor) == (15, 30)
    width = editor.gutter_width()

    for _ in range(9):
        deck.text_size.plus.click()
    assert line_heights(editor) == (24, 48)
    assert editor.gutter_width() > width
    deck.line_gap.minus.click()
    assert line_heights(editor) == (24, round(24 * 1.9))
    assert not editor.is_modified()
    assert line_heights(window.editor_area.new_file()) == (24, 46)  # new tabs too


def test_open_sections_and_settings_survive_a_restart(make_window, tmp_path):
    first = make_window(saved_settings(tmp_path))
    deck = first.right_panel
    deck.sections["outline"].header.click()  # open
    deck.sections["variables"].header.click()  # closed
    deck.text_size.plus.click()
    deck.line_gap.minus.click()
    first.close()

    second = make_window(saved_settings(tmp_path))
    deck = second.right_panel
    assert [key for key, s in deck.sections.items() if s.is_open()] == [
        "boxes", "problems", "outline", "settings"]
    assert (deck.text_size.value, deck.line_gap.value) == (16, 19)
    assert line_heights(second.editor_area.new_file()) == (16, round(16 * 1.9))

    deck.close_all.click()
    second.close()
    third = make_window(saved_settings(tmp_path))
    assert not any(s.is_open() for s in third.right_panel.sections.values())


@pytest.fixture
def open_example(make_window, tmp_path):
    window = make_window()

    def open_(name):
        shutil.copy(EXAMPLES / name, tmp_path / name)
        assert window.open_path(tmp_path / name)
        return window, window.editor_area.current()

    yield open_
    window.insight.inspector.shutdown()  # even when a test failed
    window.problems.checker.shutdown()


def answered(window, qtbot):
    qtbot.waitUntil(lambda: not window.insight.inspector.busy(), timeout=LIMIT)


def variables(window):
    """"name: type" rows, and the function names above them."""
    return [f"{r.name.text()}: {r.type.text()}" if hasattr(r, "type") else r.text()
            for r in window.right_panel.variables.rows]


def outline(window):
    return [(r.name.text(), r.place.text()) for r in window.right_panel.outline.rows]


SHAPE_VARIABLES = [
    "total", "numbers: list[int]", "result: int", "n: int",
    "main", "title: str", "scores: list[int]",
]
SHAPE_OUTLINE = [("total", "line 3"), ("greet", ""), ("main", "line 12")]


def test_variables_and_outline_come_from_ramen(open_example, qtbot):
    window, editor = open_example("shapes.rmn")
    answered(window, qtbot)
    assert variables(window) == SHAPE_VARIABLES
    assert outline(window) == SHAPE_OUTLINE

    window.right_panel.sections["outline"].set_open(True)
    window.right_panel.outline.rows[2].click()
    assert editor.textCursor().blockNumber() == 11


def test_errors_keep_the_last_good_answer_until_fixed(open_example, qtbot):
    window, editor = open_example("shapes.rmn")
    answered(window, qtbot)
    good = editor.text()

    editor.setPlainText(good + "fn broken(\n")
    window.save_current()
    answered(window, qtbot)
    assert variables(window) == SHAPE_VARIABLES
    assert outline(window) == SHAPE_OUTLINE
    assert window.right_panel.variables.note.text() == "From before the errors in this file."

    editor.setPlainText(good + "\nfn extra() -> None:\n    let flag = True\n")
    window.save_current()
    answered(window, qtbot)
    assert variables(window)[-2:] == ["extra", "flag: bool"]
    assert outline(window)[-1][0] == "extra"
    assert window.right_panel.variables.note.isHidden()


def test_a_file_with_errors_and_no_earlier_answer(open_example, qtbot):
    window, _ = open_example("type_errors.rmn")
    answered(window, qtbot)
    assert variables(window) == [] and outline(window) == []
    assert window.right_panel.outline.note.text() == "Not shown while the file has errors."


def test_the_panel_follows_the_tab_and_says_why_it_is_empty(open_example, qtbot):
    window, first = open_example("shapes.rmn")
    answered(window, qtbot)
    open_example("hello.rmn")
    answered(window, qtbot)
    assert variables(window) == [] and outline(window) == []
    assert "fully typed" in window.right_panel.variables.note.text()
    assert window.right_panel.outline.note.text() == "No functions"
    window.editor_area.show_editor(first)
    assert variables(window) == SHAPE_VARIABLES  # remembered, at once

    window.editor_area.new_file()
    assert window.right_panel.variables.note.text() == "No variables yet"
