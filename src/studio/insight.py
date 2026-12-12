"""Variables and Outline: ask ramen after each save, and keep the last good answer."""

from PySide6.QtCore import QObject

from .tools.checker import WAIT_MS
from .tools.inspector import ERRORS, Facts, Inspector

BEFORE_ERRORS = "From before the errors in this file."
HAS_ERRORS = "Not shown while the file has errors."


class InsightControl(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.inspector = Inspector(self)
        self.inspector.finished.connect(self._answered)
        area = window.editor_area
        area.opened.connect(
            lambda editor: editor.saved.connect(lambda e=editor: self._saved(e))
        )
        area.current_changed.connect(self._current_changed)
        window.right_panel.outline.clicked.connect(self.go_to_line)

    def ask(self, editor, wait: int = WAIT_MS) -> None:
        """Ask about the file of `editor`, if the file holds the text that is shown."""
        path = editor.path
        if path is None or path.suffix != ".rmn" or editor.is_modified():
            return
        if editor.changed_on_disk():
            return
        if problem := self.window.tools.problem("ramen"):
            editor.facts_note = problem.splitlines()[0]
            self.refresh()
            return
        ticket = (editor, path, editor.text())
        self.inspector.request(self.window.tools.path("ramen"), path, ticket, wait)

    def _answered(self, ticket, facts: Facts | None, why: str) -> None:
        editor, path, text = ticket
        if editor not in self.window.editor_area.editors():
            return
        if editor.path != path or editor.text() != text or editor.changed_on_disk():
            return  # the answer is about other text
        if facts:
            editor.facts, editor.facts_of = facts, (path, text)
        editor.facts_note = why
        self.refresh()

    def _saved(self, editor) -> None:
        if editor is self.window.editor_area.current():
            self.ask(editor)

    def _current_changed(self) -> None:
        editor = self.window.editor_area.current()
        if editor is not None and editor.facts_of != (editor.path, editor.text()):
            self.ask(editor)
        self.refresh()

    def refresh(self) -> None:
        editor = self.window.editor_area.current()
        facts, note = None, ""
        if editor is not None:
            if editor.facts_of and editor.facts_of[0] == editor.path:
                facts = editor.facts
            note = editor.facts_note
        if note == ERRORS:
            note = BEFORE_ERRORS if facts else HAS_ERRORS
        self.window.right_panel.show_facts(facts, note)

    def go_to_line(self, line: int) -> None:
        if editor := self.window.editor_area.current():
            editor.go_to(line, 1)
            editor.setFocus()
