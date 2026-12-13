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
from .versions import Versions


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
    """Asks ramen and boxobox for their versions while it is open."""

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.setWindowTitle("About BOXoBOX")
        self.setIconPixmap(icons.logo_pixmap(48))
        self.addButton(QMessageBox.StandardButton.Ok)
        paths = self.addButton("Tool paths…", QMessageBox.ButtonRole.ActionRole)
        paths.clicked.connect(window.edit_tool_paths)
        self.versions = Versions(window.tools, self)
        self.versions.finished.connect(self._show)
        self.setText(f"{window.about_text()}\n\nAsking for the versions…")
        self.versions.start()

    def _show(self) -> None:
        lines = [self.versions.lines[tool] for tool in ("ramen", "boxobox")]
        if self.versions.warning:
            lines.append(self.versions.warning)
        self.setText("\n\n".join([self.window.about_text(), "\n".join(lines)]))

    def done(self, result: int) -> None:
        self.versions.shutdown()
        super().done(result)
