"""The screen that says how to install RAMEN, shown when ramen is not found."""

import shutil
import sys

from PySide6.QtCore import QProcess, QProcessEnvironment, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from .. import theme
from ..tools.env import child_environment
from ..widgets import button, label

RELEASES = "https://github.com/DEVCODER100/ramen-lang/releases"

STEPS = (
    f'1. Download <b>ramen-linux.tar.gz</b> from the <a href="{RELEASES}" '
    f'style="color:{theme.BLUE}">RAMEN releases page</a>:<br>{RELEASES}',
    "2. In a terminal, in the folder where you saved it, extract it:<br>"
    "<code>tar -xzf ramen-linux.tar.gz</code>",
    "3. Go into the new folder and run the installer (it needs Python 3.10 or newer):<br>"
    "<code>cd ramen-linux<br>./install.sh</code>",
    "4. Come back here and press <b>Check again</b>.",
)


def open_url(url: str) -> None:
    """In the user's browser, which must not get the packed app's environment."""
    opener = shutil.which("xdg-open") if sys.platform.startswith("linux") else None
    if not opener:
        QDesktopServices.openUrl(QUrl(url))
        return
    process = QProcess()
    environment = QProcessEnvironment()
    for name, value in child_environment(opener).items():
        environment.insert(name, value)
    process.setProcessEnvironment(environment)
    process.setProgram(opener)
    process.setArguments([url])
    process.startDetached()


class SetupPage(QScrollArea):
    check_again = Signal()
    tool_paths = Signal()

    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QScrollArea.Shape.NoFrame)
        self.setObjectName("setupPage")
        page = QWidget()
        page.setObjectName("setupContent")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(12)
        layout.addWidget(label("Set up RAMEN", strong=True))
        intro = label(
            "BOXoBOX Studio did not find the RAMEN language. You can write and save files now. "
            "Run, Check and Build need RAMEN.",
            tone="muted",
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.steps: list[QLabel] = []
        for text in STEPS:
            step = QLabel(text)
            step.setTextFormat(Qt.TextFormat.RichText)
            step.setWordWrap(True)
            step.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
            step.linkActivated.connect(open_url)
            self.steps.append(step)
            layout.addWidget(step)
        row = QHBoxLayout()
        self.check_button = button("Check again", "outline")
        self.check_button.clicked.connect(self.check_again)
        self.paths_button = button("Tool paths…", "outline")
        self.paths_button.clicked.connect(self.tool_paths)
        for item in (self.check_button, self.paths_button):
            item.setMinimumSize(110, 28)
            row.addWidget(item)
        row.addStretch()
        layout.addLayout(row)
        self.problem = label("", tone="muted", size="small")
        self.problem.setWordWrap(True)
        self.problem.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.problem)
        layout.addStretch()
        self.setWidget(page)
