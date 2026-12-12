"""The right panel: settings, Variables, Outline, hover types and Compiler boxes."""

import re
import shutil
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QSettings
from PySide6.QtGui import QTextCursor

from studio.editor.code_editor import utf16_offset
from studio.editor.hover import expression_at
from studio.tools.inspector import Facts, TypedFunction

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


# Hover


def hover(editor, line, word, after=0):
    """The type shown with the mouse on the first letter of `word` in `line`."""
    block = editor.document().findBlockByNumber(line - 1)
    index = block.text().index(word, after)
    cursor = QTextCursor(block)
    cursor.setPosition(block.position() + utf16_offset(block.text(), index + 1))
    left = editor.cursorRect(cursor)
    return editor.type_at(QPoint(left.x() + 2, left.center().y()))


def test_hover_shows_the_right_type(open_example, qtbot):
    window, editor = open_example("shapes.rmn")
    answered(window, qtbot)
    assert hover(editor, 4, "result") == "result: int"  # where it is declared
    assert hover(editor, 5, "n ") == "n: int"
    assert hover(editor, 5, "numbers") == "numbers: list[int]"
    assert hover(editor, 6, "+") == "result + n: int"
    assert hover(editor, 13, "title") == "title: str"
    assert hover(editor, 13, '"') == '"🍜 sum": str'
    assert hover(editor, 13, "title", after=25) is None  # in the comment
    assert hover(editor, 15, "title") == "title: str"
    assert hover(editor, 15, "scores") == "scores: list[int]"
    assert hover(editor, 15, "total") == "total( scores ): int"  # spaces differ
    assert hover(editor, 10, "name") is None  # not a typed function
    assert hover(editor, 17, "main") is None


def test_hover_is_quiet_on_a_line_that_changed(open_example, qtbot):
    window, editor = open_example("shapes.rmn")
    answered(window, qtbot)
    editor.go_to(5, 1)
    editor.insertPlainText(" ")
    assert hover(editor, 5, "numbers") is None
    assert hover(editor, 6, "result") == "result: int"


def test_hover_finds_expressions_in_f_strings_and_not_in_plain_strings():
    expressions = [(1, 'f"{p.get()} x"', "str"), (1, "p.get()", "int"), (1, "p", "P"),
                   (1, "x", "bool")]
    line = "print(f'{p.get()} x', \"x\", x)"
    assert expression_at(expressions, line, 1, line.index("p.")) == ("p", "P")
    assert expression_at(expressions, line, 1, line.index("get")) == ("p.get()", "int")
    assert expression_at(expressions, line, 1, line.index(" x'") + 1) == ("f'{p.get()} x'", "str")
    assert expression_at(expressions, line, 1, line.index('"x"') + 1) is None
    assert expression_at(expressions, line, 1, len(line) - 2) == ("x", "bool")


def test_compiler_boxes_show_what_really_passed(open_example, qtbot):
    window, editor = open_example("compiled.rmn")
    values = window.right_panel.boxes.values
    qtbot.waitUntil(lambda: "passed" in values["Check"].text(), timeout=LIMIT)
    assert values["Build"].text().endswith("</span>") and values["time"].text() == "–"

    window.actions_by_id["run.build"].trigger()
    qtbot.waitUntil(lambda: "passed" in values["Build"].text(), timeout=LIMIT)
    assert re.fullmatch(r"\d+\.\d\d s", values["time"].text())

    editor.insertPlainText(" ")  # other text: nothing has passed for it
    assert "passed" not in values["Build"].text() and values["time"].text() == "–"
    window.run_control.runner.shutdown()


def test_long_names_stay_inside_the_panel(open_example, qtbot, tmp_path):
    window, editor = open_example("shapes.rmn")
    answered(window, qtbot)
    for row in window.right_panel.variables.rows:
        if hasattr(row, "type"):  # ordinary names are shown in full
            assert row.name.width() >= row.name.sizeHint().width()
    long = "a_really_long_name_that_cannot_fit_in_the_right_panel_at_all"
    editor.setPlainText(
        f"fn {long}({long}_too: dict[str, list[int]]) -> None:\n    let n = 1\n"
    )
    window.save_current()
    answered(window, qtbot)
    deck = window.right_panel
    deck.sections["outline"].set_open(True)
    qtbot.wait(50)
    assert deck.widget().width() <= deck.viewport().width()
    row = deck.variables.rows[-2]  # the parameter; the last row is n
    assert row.name.toolTip() == f"{long}_too" and row.type.width() >= 80
    assert deck.outline.rows[0].place.geometry().right() < deck.outline.rows[0].width()


def test_a_file_with_many_functions_does_not_freeze_the_window(make_window, qtbot):
    window = make_window()
    typed = tuple(
        TypedFunction(f"f{i}", i + 1, (("a", "int", i + 1), ("b", "int", i + 1)), ())
        for i in range(500)
    )
    facts = Facts(typed, tuple((f.name, f.line) for f in typed))
    clock = time.monotonic()
    window.right_panel.show_facts(facts, "")
    qtbot.wait(10)
    assert time.monotonic() - clock < 6  # it took about 20 s
    variables, functions = window.right_panel.variables, window.right_panel.outline
    # 200 variables under 100 function names, then how many are left out.
    assert len(variables.rows) == 301 and variables.rows[-1].text() == "and 800 more"
    assert variables.rows[-1].isVisible()
    assert len(functions.rows) == 201 and functions.rows[-1].text() == "and 300 more"
