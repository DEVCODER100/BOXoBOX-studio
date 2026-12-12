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
