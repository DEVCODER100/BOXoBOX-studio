import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence

from test_files import make_window  # noqa: F401  (a fixture)

TEXT = "Total = total + 1\n🍜 total\nsubtotal"


@pytest.fixture
def window(make_window):  # noqa: F811
    result = make_window()
    result.actions_by_id["file.new"].trigger()
    result.editor_area.current().setPlainText(TEXT)
    return result


@pytest.fixture
def bar(window, qtbot):
    qtbot.keySequence(window.editor_area.current(), QKeySequence("Ctrl+F"))
    return window.editor_area.find_bar


def selection(window):
    cursor = window.editor_area.current().textCursor()
    return cursor.blockNumber(), cursor.selectedText()


def test_find_goes_forward_back_and_round(window, bar, qtbot):
    assert bar.isVisible() and not bar.replacement.isVisible()
    qtbot.keyClicks(bar.query, "total")
    assert selection(window) == (0, "Total") and bar.count.text() == "1 of 4"
    qtbot.keyClick(bar.query, Qt.Key.Key_Return)
    assert bar.count.text() == "2 of 4"
    qtbot.keyClick(bar.query, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
    qtbot.keyClick(bar.query, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
    assert bar.count.text() == "4 of 4" and selection(window) == (2, "total")
    bar.next.click()
    assert bar.count.text() == "1 of 4"


def test_match_case_and_no_match(window, bar, qtbot):
    bar.match_case.click()
    qtbot.keyClicks(bar.query, "Total")
    assert bar.count.text() == "1 of 1"
    bar.query.setText("nothing")
    assert bar.count.text() == "No matches"


def test_replace_one_then_all(window, qtbot):
    editor = window.editor_area.current()
    qtbot.keySequence(editor, QKeySequence("Ctrl+H"))
    bar = window.editor_area.find_bar
    assert bar.replacement.isVisible()
    bar.query.setText("total")
    bar.replacement.setText("sum")
    bar.replace_one.click()
    assert editor.text() == "sum = total + 1\n🍜 total\nsubtotal"
    assert bar.replace_all() == 3
    assert editor.text() == "sum = sum + 1\n🍜 sum\nsubsum"
    assert editor.is_modified()
    editor.undo()  # one step takes back all three
    assert editor.text() == "sum = total + 1\n🍜 total\nsubtotal"


def test_replacement_containing_the_query_ends(window, bar):
    bar.query.setText("total")
    bar.replacement.setText("totaltotal")
    assert bar.replace_all() == 4


def test_the_selection_fills_the_search_and_escape_closes(window, qtbot):
    editor = window.editor_area.current()
    editor.setTextCursor(editor.document().find("subtotal"))
    window.actions_by_id["edit.find"].trigger()
    bar = window.editor_area.find_bar
    assert bar.query.text() == "subtotal"
    qtbot.keyClick(bar.query, Qt.Key.Key_Escape)
    assert not bar.isVisible() and editor.hasFocus()


def test_find_needs_an_open_file(make_window):  # noqa: F811
    window = make_window()
    window.actions_by_id["edit.find"].trigger()
    assert not window.editor_area.find_bar.isVisible()
