from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from .. import icons, theme
from ..editor.code_editor import tip
from .status_line import MARKS, STEPS
from ..widgets import button, label

# id, title, open at start
SECTIONS = (
    ("boxes", "Compiler boxes", True),
    ("variables", "Variables", True),
    ("problems", "Problems", True),
    ("outline", "Outline", False),
    ("settings", "Editor settings", True),
    ("changes", "Changes", False),
)


# Variables and Outline make one widget per row: thousands would freeze the window.
MAX_ROWS = 200


class Section(QFrame):
    """A titled box that opens and closes."""

    toggled = Signal(bool)

    def __init__(self, title: str, open_: bool):
        super().__init__()
        self.setProperty("panel", True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(1, 1, 1, 1)
        outer.setSpacing(0)

        self.header = button("", "section")
        self.header.setAccessibleName(title)
        self.header.setFixedHeight(32)
        row = QHBoxLayout(self.header)
        row.setContentsMargins(12, 0, 12, 0)
        name = label(title, size="small", strong=True)
        self.arrow = label("")
        for part in (name, self.arrow):
            part.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        row.addWidget(name)
        row.addStretch()
        row.addWidget(self.arrow)
        self.header.clicked.connect(lambda: self.set_open(not self.is_open()))
        outer.addWidget(self.header)

        self.body = QWidget()
        self.rows = QVBoxLayout(self.body)
        self.rows.setContentsMargins(12, 8, 12, 8)
        self.rows.setSpacing(6)
        outer.addWidget(self.body)
        self.set_open(open_)

    def is_open(self) -> bool:
        return not self.body.isHidden()

    def set_open(self, open_: bool) -> None:
        self.body.setVisible(open_)
        shape = "chevron_up" if open_ else "chevron_down"
        self.arrow.setPixmap(icons.pixmap(shape, theme.MUTED, 12))
        self.toggled.emit(open_)

    def add_row(self, name: str, value: str = "") -> None:
        row = QHBoxLayout()
        row.addWidget(label(name, tone="" if value else "muted"))
        row.addStretch()
        if value:
            row.addWidget(label(value, tone="muted"))
        self.rows.addLayout(row)


class CompilerBoxes(QWidget):
    """The steps the tools really report, and the time of the last build."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.values = {}
        names = [(step, f"{number} {step}") for number, step in enumerate(STEPS, 1)]
        for key, name in (*names, ("time", "Total time")):
            row = QHBoxLayout()
            row.addWidget(label(name))
            row.addStretch()
            self.values[key] = label("–", tone="muted")
            row.addWidget(self.values[key])
            layout.addLayout(row)

    def show_steps(self, states: dict, seconds: float | None) -> None:
        for step, state in states.items():
            sign, color = MARKS[state]
            word = "" if state is None else " passed" if state else " failed"
            self.values[step].setText(f'<span style="color: {color}">{sign}</span>{word}')
        self.values["time"].setText("–" if seconds is None else f"{seconds:.2f} s")


class ProblemRow(QFrame):
    """One error: where it is and what it says. A click goes there."""

    clicked = Signal()

    def __init__(self, problem, where: str):
        super().__init__()
        self.setObjectName("problemRow")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName(f"{where}: {problem.message}")
        self.problem = problem
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(1)
        self.where = label(where, tone="muted", size="tiny")
        self.message = label(f"{problem.type}: {problem.message}", size="small")
        for part in (self.where, self.message):
            part.setTextFormat(Qt.TextFormat.PlainText)  # messages hold < and >
            part.setWordWrap(True)
            part.setMinimumWidth(1)  # a very long word never widens the panel
            part.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            layout.addWidget(part)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit()
        else:
            super().keyPressEvent(event)


def place(problem, current) -> str:
    """"line 2, column 5", with the file name when it is not the current file."""
    parts = []
    if problem.file and (current is None or problem.file.resolve() != current.resolve()):
        parts.append(problem.file.name)
    if problem.line is not None:
        parts.append(f"line {problem.line}")
        if problem.column is not None:
            parts.append(f"column {problem.column}")
    return ", ".join(parts) or "no line"


class ProblemList(QWidget):
    """The number of errors and, under it, one row for each."""

    clicked = Signal(object)  # a Problem

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        head = QHBoxLayout()
        head.addWidget(label("Errors"))
        head.addStretch()
        self.count = label("–", tone="muted")
        head.addWidget(self.count)
        layout.addLayout(head)
        self.failure = label("", tone="muted", size="small")
        self.failure.setTextFormat(Qt.TextFormat.PlainText)
        self.failure.setWordWrap(True)
        self.failure.hide()
        layout.addWidget(self.failure)
        self.rows: list[ProblemRow] = []

    def show_problems(self, problems: list | None, current, failure: str = "") -> None:
        """None means not known: nothing was checked."""
        self.count.setText("–" if problems is None else str(len(problems)))
        color = theme.MUTED if problems is None else theme.RED if problems else theme.GREEN
        self.count.setStyleSheet(f"color: {color};")
        self.failure.setText(failure)
        self.failure.setVisible(bool(failure))
        for row in self.rows:
            row.hide()
            row.deleteLater()
        self.rows = []
        for problem in problems or []:
            row = ProblemRow(problem, place(problem, current))
            row.setToolTip(tip([problem]))
            row.clicked.connect(lambda p=problem: self.clicked.emit(p))
            self.layout().addWidget(row)
            self.rows.append(row)


class FactList(QWidget):
    """Rows that are made again for each answer of ramen, with a note above them."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.note = label("", tone="muted", size="small")
        self.note.setTextFormat(Qt.TextFormat.PlainText)
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.rows: list[QWidget] = []

    def clear(self, note: str) -> None:
        self.note.setText(note)
        self.note.setVisible(bool(note))
        for row in self.rows:
            row.hide()
            row.deleteLater()
        self.rows = []

    def add(self, row: QWidget) -> None:
        self.layout().addWidget(row)
        self.rows.append(row)

    def add_rest(self, count: int) -> None:
        """Say how many are not shown."""
        if count > 0:
            self.add(plain(f"and {count} more", "muted", "tiny"))


def plain(text: str, tone: str = "", size: str = "") -> QLabel:
    """A label for names from the user's file: never read as rich text."""
    result = label(text, tone=tone, size=size)
    result.setTextFormat(Qt.TextFormat.PlainText)
    result.setMinimumWidth(1)  # a very long name is cut, and never widens the panel
    result.setToolTip(text)
    return result


class VariableRow(QWidget):
    def __init__(self, name: str, type_: str):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.name, self.type = plain(name), plain(type_)
        # list[...] and dict[...] hold other things: blue. Simple types: purple.
        self.type.setStyleSheet(f"color: {theme.BLUE if '[' in type_ else theme.PURPLE};")
        self.type.setWordWrap(True)
        self.type.setMinimumWidth(90)
        self.type.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        row.addWidget(self.name, 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(self.type, 1)


class VariableList(FactList):
    """Name and type, as `ramen types` reports them: fully typed functions only."""

    def show_facts(self, facts, note: str) -> None:
        functions = [f for f in facts.typed if f.variables] if facts else []
        if facts and not functions:
            note = note or "No variables. Only fully typed functions are listed."
        self.clear(note or ("" if facts else "No variables yet"))
        shown = hidden = 0
        for function in functions:
            found = list(dict.fromkeys((v[0], v[1]) for v in function.variables))
            fit = found[: MAX_ROWS - shown]
            if fit and len(functions) > 1:
                self.add(plain(function.name, "muted", "tiny"))
            for name, type_ in fit:
                self.add(VariableRow(name, type_))
            shown += len(fit)
            hidden += len(found) - len(fit)
        self.add_rest(hidden)


class OutlineList(FactList):
    """The functions of the file. One with a line can be clicked."""

    clicked = Signal(int)  # a line

    def show_facts(self, facts, note: str) -> None:
        if facts and not facts.outline:
            note = note or "No functions"
        self.clear(note or ("" if facts else "No functions yet"))
        outline = facts.outline if facts else ()
        for name, line in outline[:MAX_ROWS]:
            self.add(self._row(name, line))
        self.add_rest(len(outline) - MAX_ROWS)

    def _row(self, name: str, line: int | None) -> QWidget:
        item = QWidget() if line is None else button("", "outlineRow")
        row = QHBoxLayout(item)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        item.setFixedHeight(20)
        item.name = plain(name, "muted" if line is None else "")
        item.place = plain("" if line is None else f"line {line}", "muted")
        row.addWidget(item.name)
        row.addStretch()
        row.addWidget(item.place)
        if line is not None:
            item.setAccessibleName(f"{name}, line {line}")
            for part in (item.name, item.place):
                part.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            item.clicked.connect(lambda _=False, n=line: self.clicked.emit(n))
        return item


class Stepper(QWidget):
    """A label with minus and plus buttons around a number."""

    changed = Signal(int)

    def __init__(self, name: str, value: int, low: int, high: int):
        super().__init__()
        self.value, self.low, self.high = value, low, high
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        row.addWidget(label(name), 1)
        self.minus = button("−", "outline")
        self.number = label(str(value))
        self.plus = button("+", "outline")
        self.number.setFixedWidth(24)
        self.number.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for item, word, step in ((self.minus, "down", -1), (self.plus, "up", 1)):
            item.setFixedSize(28, 26)
            item.setAccessibleName(f"{name} {word}")
            item.clicked.connect(lambda _=False, s=step: self.set_value(self.value + s))
        row.addWidget(self.minus)
        row.addWidget(self.number)
        row.addWidget(self.plus)

    def set_value(self, value: int) -> None:
        value = max(self.low, min(self.high, value))
        if value != self.value:
            self.value = value
            self.number.setText(str(value))
            self.changed.emit(value)


class RightPanel(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setMinimumWidth(theme.RIGHT_PANEL_MIN)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)

        column = QWidget()
        column.setObjectName("rightColumn")
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.open_all = button("Open all", "outline")
        self.close_all = button("Close all", "outline")
        for item, open_ in ((self.open_all, True), (self.close_all, False)):
            item.setFixedHeight(24)
            item.setStyleSheet(f"font-size: {theme.TINY_SIZE}px;")
            item.clicked.connect(lambda _=False, o=open_: self.set_all(o))
            buttons.addWidget(item, 1)
        layout.addLayout(buttons)

        self.sections = {}
        for key, title, open_ in SECTIONS:
            self.sections[key] = Section(title, open_)
            layout.addWidget(self.sections[key])
        layout.addStretch()
        self.setWidget(column)
        column.setAutoFillBackground(False)

        self.boxes = CompilerBoxes()
        self.sections["boxes"].rows.addWidget(self.boxes)
        self.variables = VariableList()
        self.sections["variables"].rows.addWidget(self.variables)
        self.problem_list = ProblemList()
        self.sections["problems"].rows.addWidget(self.problem_list)
        self.outline = OutlineList()
        self.sections["outline"].rows.addWidget(self.outline)
        self.sections["changes"].add_row("Comes later")
        self.text_size = Stepper("Text size", theme.TEXT_SIZE, theme.TEXT_SIZE_MIN, theme.TEXT_SIZE_MAX)
        self.line_gap = Stepper("Line gap", theme.LINE_GAP, theme.LINE_GAP_MIN, theme.LINE_GAP_MAX)
        self.sections["settings"].rows.addWidget(self.text_size)
        self.sections["settings"].rows.addWidget(self.line_gap)
        self.show_facts(None, "")

    def show_facts(self, facts, note: str) -> None:
        for part in (self.variables, self.outline):
            part.hide()  # filled while visible, hundreds of rows freeze the window
            part.show_facts(facts, note)
            part.show()

    def use_settings(self, settings) -> None:
        """Restore what is open and the editor settings, and remember changes."""
        steppers = {"editor/textSize": self.text_size, "editor/lineGap": self.line_gap}
        for key, stepper in steppers.items():
            stepper.set_value(settings.value(key, stepper.value, int))
            stepper.changed.connect(lambda value, k=key: settings.setValue(k, value))
        for name, section in self.sections.items():
            key = f"deck/{name}Open"
            section.set_open(settings.value(key, section.is_open(), bool))
            section.toggled.connect(lambda open_, k=key: settings.setValue(k, open_))

    def set_all(self, open_: bool) -> None:
        for section in self.sections.values():
            section.set_open(open_)
