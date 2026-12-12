import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import pytest

from studio import theme
from studio.app import setup_app
from studio.main_window import MainWindow


@pytest.fixture(scope="session", autouse=True)
def styled_app(qapp):
    setup_app(qapp)
    return qapp


@pytest.fixture
def window(qtbot):
    result = MainWindow()
    qtbot.addWidget(result)
    result.resize(theme.WINDOW_WIDTH, theme.WINDOW_HEIGHT)
    result.show()
    result.activateWindow()
    qtbot.waitActive(result)
    return result


@pytest.fixture
def make_window(qtbot):
    """Windows whose questions to the user are answered by the test."""
    def make(settings=None):
        result = MainWindow(settings)
        result.asked, result.answer, result.errors = [], "discard", []
        result.ask_unsaved = lambda name: result.asked.append(name) or result.answer
        result.confirm_overwrite = lambda path: False
        result.confirm_large = lambda path, size: False
        result.ask_save_path = lambda editor: None
        result.show_error = result.errors.append
        qtbot.addWidget(result, before_close_func=lambda w: setattr(w, "answer", "discard"))
        result.resize(theme.WINDOW_WIDTH, theme.WINDOW_HEIGHT)
        result.show()
        result.activateWindow()
        qtbot.waitUntil(result.isActiveWindow)  # or shortcuts are not delivered
        return result

    return make
