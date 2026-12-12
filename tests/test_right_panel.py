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
