"""Every menu item and shortcut of the design (design/screenshots/menus.png).

This table is written out again here on purpose: the test must not take it from the app.
"""

import pytest
from PySide6.QtCore import SIGNAL
from PySide6.QtGui import QKeySequence

# (menu, [(text, shortcut as shown, greyed out)])
EXPECTED = [
    ("File", [("New file", "Ctrl+N", False), ("New window", "Ctrl+Shift+N", True),
              ("Open file…", "Ctrl+O", False), ("Open folder…", "Ctrl+K Ctrl+O", False),
              ("Save", "Ctrl+S", False), ("Save as…", "Ctrl+Shift+S", False),
              ("Auto save", "On", False), ("Share…", "", True)]),
    ("Edit", [("Undo", "Ctrl+Z", False), ("Redo", "Ctrl+Shift+Z", False), ("Cut", "Ctrl+X", False),
              ("Copy", "Ctrl+C", False), ("Paste", "Ctrl+V", False), ("Find", "Ctrl+F", False),
              ("Replace", "Ctrl+H", False), ("Format file", "", False)]),
    ("Selection", [("Select all", "Ctrl+A", False), ("Select line", "Ctrl+L", False),
                   ("Expand selection", "Shift+Alt+Right", True)]),
    ("View", [("Explorer", "Ctrl+Shift+E", False), ("Search", "Ctrl+Shift+F", False),
              ("Source control", "Ctrl+Shift+G", True), ("Sidebar", "Ctrl+B", False),
              ("Terminal", "Ctrl+`", False), ("Control deck", "Ctrl+Alt+B", False),
              ("IR view", "", False), ("C view", "", False)]),
    ("Go", [("Go to file…", "Ctrl+P", True), ("Go to line…", "Ctrl+G", False),
            ("Back", "Alt+Left", True), ("Forward", "Alt+Right", True)]),
    ("Run", [("Run file", "Ctrl+F5", False), ("Build", "Ctrl+Shift+B", False),
             ("Build and run", "", False), ("Check for errors", "", False),
             ("Run tests", "", False), ("Memory limit…", "", False)]),
    ("Terminal", [("New terminal", "Ctrl+Shift+`", False), ("Run current file", "", False),
                  ("Clear", "", False), ("RAMEN prompt", "", False)]),
    ("⋯", [("Keyboard shortcuts", "", True), ("Color theme", "", True),
           ("About BOXoBOX", "", False)]),
]


def menus_of(window):
    return [(top.text(), top.menu().actions()) for top in window.menu_bar.actions()]


def test_every_menu_and_item(window):
    found = [
        (title, [(a.text(), a.property("shortcutLabel"), not a.isEnabled()) for a in actions])
        for title, actions in menus_of(window)
    ]
    assert found == EXPECTED


def test_every_shortcut_is_bound(window):
    for _, actions in menus_of(window):
        for action in actions:
            label = action.property("shortcutLabel")
            if label in ("", "On"):
                continue
            wanted = QKeySequence(label.replace("Ctrl+K Ctrl+O", "Ctrl+K, Ctrl+O"))
            assert wanted in action.shortcuts(), action.text()


SHORTCUTS = [
    (text, shortcut.replace("Ctrl+K Ctrl+O", "Ctrl+K, Ctrl+O"))
    for _, items in EXPECTED for text, shortcut, greyed in items
    if shortcut not in ("", "On") and not greyed
]


@pytest.mark.parametrize("text, shortcut", SHORTCUTS)
def test_pressing_the_shortcut_triggers_the_item(window, qtbot, text, shortcut):
    action = next(a for _, actions in menus_of(window) for a in actions
                  if a.text() == text and QKeySequence(shortcut) in a.shortcuts())
    with qtbot.waitSignal(action.triggered, timeout=1000):
        qtbot.keySequence(window, QKeySequence(shortcut))


def test_auto_save_shows_on_and_off(window):
    action = window.actions_by_id["file.auto_save"]
    action.trigger()
    assert action.property("shortcutLabel") == "Off"
    assert window.status_bar.auto_save.text() == "Auto save off"
    action.trigger()
    assert action.property("shortcutLabel") == "On"
    assert window.status_bar.auto_save.text() == "Auto save on"


def test_every_item_that_is_not_greyed_out_does_something(window):
    """Part 7 built the last items that said "comes in Part 7"."""
    for _, actions in menus_of(window):
        for action in actions:
            if action.isEnabled() and action.text() != "Auto save":
                assert action.receivers(SIGNAL("triggered(bool)")) > 0, action.text()
    window.actions_by_id["edit.format"].trigger()
    assert window.status_bar.note.text() == "Open a file first"
    window.actions_by_id["run.tests"].trigger()
    assert window.status_bar.note.text() == "Open a folder or a file to run tests"


def test_about(window):
    assert "BOXoBOX Studio 0.1.0" in window.about_text()
    window.actions_by_id["more.about"].trigger()
