import pytest
from PySide6.QtGui import QKeySequence

PANELS = [
    ("sidebar", "files_button", "view.sidebar", "Ctrl+B"),
    ("output_panel", "terminal_button", "view.terminal", "Ctrl+`"),
    ("right_panel", "deck_button", "view.deck", "Ctrl+Alt+B"),
]


@pytest.mark.parametrize("panel, button, action, shortcut", PANELS)
def test_panel_toggles(window, qtbot, panel, button, action, shortcut):
    widget = getattr(window, panel)
    for hide_or_show in (
        getattr(window, button).click,
        window.actions_by_id[action].trigger,
        lambda: qtbot.keySequence(window, QKeySequence(shortcut)),
    ):
        assert widget.isVisible()
        hide_or_show()
        assert not widget.isVisible()
        hide_or_show()
        assert widget.isVisible()


def test_panels_can_be_resized_and_keep_their_size(window):
    window.main_splitter.setSizes([300, 700, 320])
    width = window.sidebar.width()
    assert width > 280
    window.files_button.click()
    window.files_button.click()
    assert window.sidebar.width() == width

    window.center_splitter.setSizes([400, 400])
    assert window.output_panel.height() > 300


def test_a_bigger_window_grows_the_editor_only(window):
    before = window.editor_area.size()
    window.resize(1600, 1000)
    assert window.sidebar.width() == 226
    assert window.right_panel.width() == 290
    assert window.output_panel.height() == 212
    assert window.editor_area.width() == before.width() + 160
    assert window.editor_area.height() == before.height() + 100


def test_activity_bar(window):
    buttons = window.activity_bar.buttons
    buttons["search"].click()
    assert window.sidebar.title.text() == "Search"
    assert buttons["search"].property("active")
    buttons["explorer"].click()
    assert window.sidebar.title.text() == "Explorer"
    buttons["explorer"].click()  # a second click closes the sidebar
    assert not window.sidebar.isVisible()
    assert not buttons["explorer"].property("active")
    assert not buttons["source_control"].isEnabled()


def test_view_explorer_and_search_open_a_hidden_sidebar(window):
    window.files_button.click()
    window.actions_by_id["view.search"].trigger()
    assert window.sidebar.isVisible()
    assert window.sidebar.view == "search"
    window.actions_by_id["view.explorer"].trigger()
    assert window.sidebar.view == "explorer"


def test_new_terminal_shows_the_output_panel(window):
    window.terminal_button.click()
    window.actions_by_id["terminal.new"].trigger()
    assert window.output_panel.isVisible()


def test_clear_empties_the_output(window):
    window.output_panel.text.setPlainText("255")
    window.actions_by_id["terminal.clear"].trigger()
    assert window.output_panel.text.toPlainText() == ""


def test_sections_open_and_close(window):
    deck = window.right_panel
    sections = deck.sections
    assert [key for key, s in sections.items() if s.is_open()] == [
        "boxes", "variables", "problems", "settings"]
    deck.close_all.click()
    assert not any(s.is_open() for s in sections.values())
    deck.open_all.click()
    assert all(s.is_open() for s in sections.values())
    sections["outline"].header.click()
    assert not sections["outline"].is_open()


def test_text_size_buttons_stay_in_range(window):
    stepper = window.right_panel.text_size
    stepper.plus.click()
    assert stepper.number.text() == "16"
    for _ in range(30):
        stepper.minus.click()
    assert stepper.number.text() == "11"
