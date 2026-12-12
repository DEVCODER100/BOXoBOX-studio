"""Find and replace in the file of the current tab. Plain text, no patterns."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor, QTextDocument
from PySide6.QtWidgets import QApplication, QFrame, QGridLayout, QLineEdit

from ..widgets import button, label


class FindBar(QFrame):
    def __init__(self, current_editor):
        """`current_editor()` returns the editor to search in, or None."""
        super().__init__()
        self.current_editor = current_editor
        self.setObjectName("findBar")
        grid = QGridLayout(self)
        grid.setContentsMargins(12, 8, 12, 8)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)

        self.query = self._field("Find")
        self.query.textChanged.connect(self._query_changed)
        self.query.returnPressed.connect(self._enter)
        self.match_case = self._button("Aa", "Match case")
        self.match_case.setCheckable(True)
        self.match_case.toggled.connect(self._query_changed)
        self.previous = self._button("‹", "Previous (Shift+Enter)")
        self.previous.clicked.connect(lambda: self.find(backward=True))
        self.next = self._button("›", "Next (Enter)")
        self.next.clicked.connect(lambda: self.find())
        self.count = label("", tone="muted", size="small")
        self.count.setMinimumWidth(90)
        self.close_button = self._button("×", "Close (Esc)")
        self.close_button.clicked.connect(self.close_bar)

        self.replacement = self._field("Replace with")
        self.replacement.returnPressed.connect(self.replace)
        self.replace_one = self._button("Replace")
        self.replace_one.clicked.connect(self.replace)
        self.replace_every = self._button("Replace all")
        self.replace_every.clicked.connect(self.replace_all)

        row = (self.query, self.match_case, self.previous, self.next, self.count, self.close_button)
        for column, widget in enumerate(row):
            grid.addWidget(widget, 0, column)
        grid.addWidget(self.replacement, 1, 0)
        grid.addWidget(self.replace_one, 1, 1, 1, 2)
        grid.addWidget(self.replace_every, 1, 3, 1, 2)
        grid.setColumnStretch(0, 1)
        self.hide()

    def _field(self, hint: str) -> QLineEdit:
        result = QLineEdit()
        result.setPlaceholderText(hint)
        result.setAccessibleName(hint)
        return result

    def _button(self, text: str, tip: str = ""):
        result = button(text, "outline")
        result.setToolTip(tip)
        result.setAccessibleName(tip or text)
        return result

    def open(self, replace: bool = False) -> None:
        editor = self.current_editor()
        if editor is None:
            return
        replace = replace and not editor.isReadOnly()
        for widget in (self.replacement, self.replace_one, self.replace_every):
            widget.setVisible(replace)
        self.show()
        selected = editor.textCursor().selectedText()
        if selected and " " not in selected:
            self.query.setText(selected)
        self.count.setText("")
        self.query.setFocus()
        self.query.selectAll()

    def close_bar(self) -> None:
        self.hide()
        if editor := self.current_editor():
            editor.setFocus()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close_bar()
        else:
            super().keyPressEvent(event)

    def _enter(self) -> None:
        shift = QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier
        self.find(backward=bool(shift))

    def _flags(self) -> QTextDocument.FindFlag:
        if self.match_case.isChecked():
            return QTextDocument.FindFlag.FindCaseSensitively
        return QTextDocument.FindFlag(0)

    def _matches(self, editor) -> list[int]:
        """Where each match starts."""
        document, text = editor.document(), self.query.text()
        found, starts = document.find(text, 0, self._flags()), []
        while text and not found.isNull():
            starts.append(found.selectionStart())
            found = document.find(text, found, self._flags())
        return starts

    def _query_changed(self) -> None:
        """Jump to the first match from where the selection starts."""
        editor = self.current_editor()
        if editor is None or not self.isVisible():
            return
        cursor = editor.textCursor()
        cursor.setPosition(cursor.selectionStart())
        editor.setTextCursor(cursor)
        self.find()

    def find(self, backward: bool = False) -> bool:
        editor, text = self.current_editor(), self.query.text()
        if editor is None or not text:
            self.count.setText("")
            return False
        flags = self._flags()
        if backward:
            flags |= QTextDocument.FindFlag.FindBackward
        document = editor.document()
        found = document.find(text, editor.textCursor(), flags)
        if found.isNull():  # go round
            end = QTextCursor(document)
            if backward:
                end.movePosition(QTextCursor.MoveOperation.End)
            found = document.find(text, end, flags)
        if found.isNull():
            self.count.setText("No matches")
            return False
        editor.setTextCursor(found)
        editor.ensureCursorVisible()
        starts = self._matches(editor)
        self.count.setText(f"{starts.index(found.selectionStart()) + 1} of {len(starts)}")
        return True

    def _is_match(self, selected: str) -> bool:
        if self.match_case.isChecked():
            return selected == self.query.text()
        return selected.lower() == self.query.text().lower()

    def replace(self) -> None:
        editor = self.current_editor()
        if editor is None or editor.isReadOnly() or not self.query.text():
            return
        cursor = editor.textCursor()
        if cursor.hasSelection() and self._is_match(cursor.selectedText()):
            cursor.insertText(self.replacement.text())
            editor.setTextCursor(cursor)
        self.find()

    def replace_all(self) -> int:
        """Replace every match, as one step for undo."""
        editor, text = self.current_editor(), self.query.text()
        if editor is None or editor.isReadOnly() or not text:
            return 0
        document = editor.document()
        edit, count = QTextCursor(document), 0
        edit.beginEditBlock()
        found = document.find(text, 0, self._flags())
        while not found.isNull():
            edit.setPosition(found.selectionStart())
            edit.setPosition(found.selectionEnd(), QTextCursor.MoveMode.KeepAnchor)
            edit.insertText(self.replacement.text())
            count += 1
            found = document.find(text, edit, self._flags())
        edit.endEditBlock()
        self.count.setText(f"{count} replaced")
        return count
