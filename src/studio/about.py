"""The About box, and the dialog for the paths of the tools."""

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
)

from . import icons
from .tools.config import REPOS, found_path
from .tools.runner import Result, Runner


class ToolPathsDialog(QDialog):
    def __init__(self, tools, parent=None):
        super().__init__(parent)
        self.tools = tools
        self.setWindowTitle("Tool paths")
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        self.fields: dict[str, QLineEdit] = {}
        for tool in REPOS:
            layout.addWidget(QLabel(f"Path to {tool} (empty: found automatically)"))
            field = self.fields[tool] = QLineEdit(tools.chosen[tool])
            field.setPlaceholderText(str(found_path(tool)))
            field.setAccessibleName(f"Path to {tool}")
            layout.addWidget(field)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def accept(self) -> None:
        for tool, field in self.fields.items():
            self.tools.set_path(tool, field.text())
        super().accept()


class AboutBox(QMessageBox):
    """Asks ramen for its version while it is open."""

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.setWindowTitle("About BOXoBOX")
        self.setIconPixmap(icons.logo_pixmap(48))
        self.addButton(QMessageBox.StandardButton.Ok)
        paths = self.addButton("Tool paths…", QMessageBox.ButtonRole.ActionRole)
        paths.clicked.connect(self._edit_paths)
        self.runner = Runner(self)
        self._answer = ""
        self.runner.output.connect(self._collect)
        self.runner.finished.connect(self._version)
        self.ask_version()

    def _collect(self, text: str) -> None:
        self._answer += text

    def _show(self, version: str) -> None:
        self.setText(f"{self.window.about_text()}\n\n{version}")

    def ask_version(self) -> None:
        if self.runner.is_running():
            return
        if problem := self.window.tools.problem("ramen"):
            self._show(problem)
            return
        self._answer = ""
        self._show("Asking ramen for its version…")
        self.runner.start(self.window.tools.path("ramen"), ["--version"], report=False)

    def _version(self, result: Result) -> None:
        answer = self._answer.strip()
        if result.exit_code == 0 and answer:
            self._show(answer.splitlines()[0])
        else:
            self._show("ramen did not tell its version.")

    def _edit_paths(self) -> None:
        self.paths_dialog = ToolPathsDialog(self.window.tools, self.window)
        self.paths_dialog.accepted.connect(self.window.check_tools)
        self.paths_dialog.open()

    def done(self, result: int) -> None:
        self.runner.shutdown()
        super().done(result)
