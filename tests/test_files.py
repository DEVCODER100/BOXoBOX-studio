import os

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QKeySequence

from studio.files import LARGE_BYTES

TEXT = "let x = 1\n# héllo ñ 日本語 🍜\n"


@pytest.fixture
def window(make_window):
    return make_window()


@pytest.fixture
def path(tmp_path):
    result = tmp_path / "main.rmn"
    result.write_text(TEXT, encoding="utf-8")
    return result


def trigger(window, action_id):
    window.actions_by_id[action_id].trigger()


def title(window, index=0):
    return window.editor_area.tabs.tabText(index)


def test_open_edit_save_and_reopen(make_window, path, qtbot):
    window = make_window()
    assert window.open_path(path)
    editor = window.editor_area.current()
    assert editor.text() == TEXT
    qtbot.keyClicks(editor, "# new ")
    assert title(window) == "• main.rmn"
    qtbot.keySequence(window, QKeySequence("Ctrl+S"))
    assert title(window) == "main.rmn" and not editor.timer.isActive()
    window.close_editor(editor)
    assert window.editor_area.editors() == []
    other = make_window()
    other.open_path(path)
    assert other.editor_area.current().text() == "# new " + TEXT


def test_opening_twice_uses_one_tab(window, path):
    window.open_path(path)
    window.open_path(path)
    assert len(window.editor_area.editors()) == 1


def test_auto_save_after_typing_stops(window, path, qtbot):
    window.open_path(path)
    editor = window.editor_area.current()
    qtbot.keyClicks(editor, "ab")
    assert path.read_text(encoding="utf-8") == TEXT  # not while typing
    qtbot.waitUntil(lambda: path.read_text(encoding="utf-8") == "ab" + TEXT, timeout=3000)
    assert not editor.is_modified()
    assert window.status_bar.auto_save.text() == "Auto save on"


def test_auto_save_after_undo(window, path, qtbot):
    window.open_path(path)
    editor = window.editor_area.current()
    qtbot.keyClicks(editor, "ab")
    qtbot.waitUntil(lambda: path.read_text(encoding="utf-8") == "ab" + TEXT, timeout=3000)
    editor.undo()
    qtbot.waitUntil(lambda: path.read_text(encoding="utf-8") == TEXT, timeout=3000)


def test_auto_save_off(window, path, qtbot):
    window.open_path(path)
    trigger(window, "file.auto_save")
    editor = window.editor_area.current()
    qtbot.keyClicks(editor, "ab")
    with qtbot.waitSignal(editor.idle, timeout=3000):
        pass
    assert path.read_text(encoding="utf-8") == TEXT
    trigger(window, "file.auto_save")  # turning it on saves what is waiting
    assert path.read_text(encoding="utf-8") == "ab" + TEXT


def test_auto_save_does_not_overwrite_a_change_from_outside(window, path, qtbot):
    window.open_path(path)
    editor = window.editor_area.current()
    path.write_text("theirs\n")
    qtbot.keyClicks(editor, "mine")
    assert not window.auto_save(editor)
    window.save_current()  # Ctrl+S asks first; the answer here is no
    assert path.read_text() == "theirs\n" and editor.is_modified()
    assert "changed on disk" in window.status_bar.note.text()
    window.confirm_overwrite = lambda p: True
    window.save_current()
    assert path.read_text(encoding="utf-8") == "mine" + TEXT


def test_a_new_empty_file_closes_without_asking(window):
    trigger(window, "file.new")
    assert not window.editor_area.current().is_modified()
    assert not window.editor_area.current().document().isUndoAvailable()
    window.close_current()
    assert window.asked == [] and window.editor_area.editors() == []


@pytest.mark.parametrize("answer, tabs, saved", [
    ("cancel", 1, ""), ("discard", 0, ""), ("save", 0, "hello"),
])
def test_closing_unsaved_work_asks(window, tmp_path, qtbot, answer, tabs, saved):
    target = tmp_path / "new.rmn"
    window.ask_save_path = lambda editor: target
    trigger(window, "file.new")
    qtbot.keyClicks(window.editor_area.current(), "hello")
    window.answer = answer
    window.close_current()
    assert window.asked == ["Untitled 1"]
    assert len(window.editor_area.editors()) == tabs
    assert (target.read_text() if target.exists() else "") == saved


def test_closing_the_window_can_be_cancelled(window, qtbot):
    trigger(window, "file.new")
    qtbot.keyClicks(window.editor_area.current(), "keep")
    window.answer = "cancel"
    assert not window.close()
    assert window.isVisible() and window.editor_area.current().text() == "keep"


def test_closing_saves_without_asking_when_auto_save_is_on(window, path, qtbot):
    window.open_path(path)
    qtbot.keyClicks(window.editor_area.current(), "z")
    assert window.close()
    assert window.asked == []
    assert path.read_text(encoding="utf-8") == "z" + TEXT


def test_cancelling_save_as_keeps_the_tab(window, qtbot):
    trigger(window, "file.new")
    qtbot.keyClicks(window.editor_area.current(), "x")
    window.answer = "save"  # ...and then cancel the file dialog
    window.close_current()
    assert window.editor_area.current().text() == "x"


@pytest.mark.skipif(os.geteuid() == 0, reason="root can write anywhere")
def test_a_failed_save_shows_an_error_and_loses_nothing(window, tmp_path, qtbot):
    folder = tmp_path / "locked"
    folder.mkdir()
    path = folder / "a.rmn"
    path.write_text("old\n")
    window.open_path(path)
    editor = window.editor_area.current()
    qtbot.keyClicks(editor, "new ")
    folder.chmod(0o500)
    try:
        window.save_current()
        assert window.errors and "a.rmn" in window.errors[0]
        assert not window.auto_save(editor)
        window.answer = "save"
        window.close_current()  # the save fails again, so the tab stays
        assert editor.text() == "new old\n" and editor.is_modified()
        assert window.editor_area.editors() == [editor]
        assert path.read_text() == "old\n"
        assert [p.name for p in folder.iterdir()] == ["a.rmn"]  # no half-written file
    finally:
        folder.chmod(0o700)


def test_a_file_that_cannot_be_opened(window, tmp_path):
    bad = tmp_path / "bad.rmn"
    bad.write_bytes(b"\xff\xfe")
    assert not window.open_path(bad)
    assert window.errors and window.editor_area.editors() == []


def test_edit_menu(window, qtbot):
    trigger(window, "file.new")
    editor = window.editor_area.current()
    qtbot.keyClicks(editor, "abc")
    trigger(window, "selection.all")
    trigger(window, "edit.copy")
    trigger(window, "edit.cut")
    assert editor.text() == ""
    trigger(window, "edit.paste")
    trigger(window, "edit.paste")
    assert editor.text() == "abcabc"
    trigger(window, "edit.undo")
    assert editor.text() == "abc"
    trigger(window, "edit.redo")
    assert editor.text() == "abcabc"
    qtbot.keySequence(editor, QKeySequence("Ctrl+L"))
    assert editor.textCursor().selectedText() == "abcabc"


def test_ctrl_k_ctrl_o_works_while_typing(window, qtbot):
    trigger(window, "file.new")
    editor = window.editor_area.current()
    action = window.actions_by_id["file.open_folder"]
    with qtbot.waitSignal(action.triggered, timeout=1000):
        qtbot.keySequence(editor, QKeySequence("Ctrl+K, Ctrl+O"))


def test_the_open_dialogs(window, path):
    trigger(window, "file.open_file")
    window.file_dialog.selectFile(str(path))
    window.file_dialog.accept()
    assert window.editor_area.current().path == path
    trigger(window, "file.open_folder")
    window.file_dialog.filesSelected.emit([str(path.parent)])
    assert window.folder == path.parent


def test_go_to_line(window, path):
    window.open_path(path)
    trigger(window, "go.line")
    window.line_dialog.setIntValue(2)
    window.line_dialog.accept()
    assert window.editor_area.current().textCursor().blockNumber() == 1


def test_folder_and_tabs_are_remembered(make_window, tmp_path, path, qtbot):
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    window = make_window(settings)
    second = tmp_path / "b.rmn"
    second.write_text("b\n")
    window.open_folder(tmp_path)
    window.open_path(path)
    window.open_path(second)
    window.open_path(path)
    trigger(window, "file.auto_save")
    assert window.close()

    again = make_window(settings)
    again.restore_session()
    assert again.folder == tmp_path
    assert [e.path for e in again.editor_area.editors()] == [path, second]
    assert again.editor_area.current().path == path
    assert not again.actions_by_id["file.auto_save"].isChecked()

    second.unlink()
    third = make_window(settings)
    third.restore_session()
    assert [e.path for e in third.editor_area.editors()] == [path]
    assert "b.rmn" in third.status_bar.note.text()


def test_closing_the_tab_of_a_removed_file_asks_first(window, path):
    assert window.open_path(path)
    path.unlink()
    window.answer = "cancel"
    window.close_current()
    assert window.asked == [path.name] and window.editor_area.editors()
    window.answer = "discard"
    window.close_current()
    assert not window.editor_area.editors() and not path.exists()


def test_a_very_large_file_is_opened_only_after_a_yes(make_window, tmp_path):
    window = make_window()
    large = tmp_path / "large.txt"
    large.write_bytes(b"a line\n" * (LARGE_BYTES // 7 + 1))
    asked = []
    window.confirm_large = lambda path, size: asked.append(path.name) or False
    assert not window.open_path(large)
    assert asked == ["large.txt"] and not window.editor_area.editors()
    window.confirm_large = lambda path, size: asked.append(path.name) or True
    assert window.open_path(large) and len(window.editor_area.editors()) == 1
    assert window.open_path(large) and len(asked) == 2  # it is open: no second question


def test_reopening_the_last_tabs_asks_before_a_very_large_file(make_window, tmp_path):
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    large = tmp_path / "large.txt"
    large.write_bytes(b"a line\n" * (LARGE_BYTES // 7 + 1))
    first = make_window(settings)
    first.confirm_large = lambda path, size: True
    assert first.open_path(large)
    again = make_window(settings)
    again.restore_session()  # the answer of make_window is no
    assert not again.editor_area.editors()
