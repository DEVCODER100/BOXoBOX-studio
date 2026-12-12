"""Colors for RAMEN code.

The word lists are the app's own (docs/DECISIONS.md, question k). They were
checked by asking `ramen check` which words it refuses as a variable name.
"""

from PySide6.QtCore import QRegularExpression
from PySide6.QtGui import QColor, QSyntaxHighlighter, QTextCharFormat

from .. import theme

DECLARE_WORDS = ("let", "mut", "fn", "class")
FLOW_WORDS = (
    "if", "elif", "else", "for", "while", "in", "break", "continue", "return", "pass",
    "match", "case", "try", "except", "finally", "raise", "assert", "import", "from", "as",
    "pyimport",
    "and", "or", "not",
)
TYPE_WORDS = ("int", "float", "str", "bool", "list", "dict", "set", "tuple")
VALUE_WORDS = ("True", "False", "None")
PRINT_WORDS = ("print",)

WORD_COLORS = {
    word: color
    for words, color in (
        (DECLARE_WORDS, theme.PURPLE),
        (FLOW_WORDS, theme.PINK),
        (TYPE_WORDS, theme.BLUE),
        (VALUE_WORDS, theme.GREEN),
        (PRINT_WORDS, theme.RED),
    )
    for word in words
}

# QRegularExpression counts like Qt does, so emoji do not shift the colors.
TOKEN = QRegularExpression(
    r"(?<comment>#.*)"
    r'|(?<triple>"""|' r"''')"
    r'|(?<string>"(?:\\.|[^"\\])*"?|' r"'(?:\\.|[^'\\])*'?)"
    r"|(?<number>\b(?:0[xXbBoO][0-9A-Fa-f_]+|\d[\d_]*(?:\.\d+)?(?:[eE][+-]?\d+)?)\b)"
    r"|(?<word>\b[^\W\d]\w*)",
    QRegularExpression.PatternOption.UseUnicodePropertiesOption,
)
TRIPLES = {1: '"""', 2: "'''"}  # block state: inside which long string


class RamenHighlighter(QSyntaxHighlighter):
    def highlightBlock(self, text: str) -> None:
        self.setCurrentBlockState(0)
        length = len(text.encode("utf-16-le")) // 2
        position = 0
        state = self.previousBlockState()
        if state in TRIPLES:
            position = self._long_string(text, length, 0, 0, state)

        while position < length:
            found = TOKEN.match(text, position)
            if not found.hasMatch():
                break
            start, end = found.capturedStart(), found.capturedEnd()
            if found.captured("comment"):
                self._paint(start, end - start, theme.MUTED)
            elif found.captured("triple"):
                state = 1 if found.captured("triple") == '"""' else 2
                end = self._long_string(text, length, start, end, state)
            elif found.captured("string") or found.captured("number"):
                self._paint(start, end - start, theme.GREEN)
            elif found.captured("word") in WORD_COLORS:
                self._paint(start, end - start, WORD_COLORS[found.captured("word")])
            position = end

    def _long_string(self, text: str, length: int, start: int, search: int, state: int) -> int:
        """Color a triple-quoted string from `start`; return where it ends."""
        close = QRegularExpression(TRIPLES[state]).match(text, search)
        if close.hasMatch():
            end = close.capturedEnd()
        else:
            end = length
            self.setCurrentBlockState(state)
        self._paint(start, end - start, theme.GREEN)
        return end

    def _paint(self, start: int, count: int, color: str) -> None:
        look = QTextCharFormat()
        look.setForeground(QColor(color))
        self.setFormat(start, count, look)
