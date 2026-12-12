import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QTextCursor

from studio import files, theme
from studio.editor.code_editor import CodeEditor

SAMPLE = '''# sample: 3 for print
let scores: list[int] = [72, 88]
for s in scores:
    if s:
        print("héllo 🍜 # not a comment", s)
x = "🍜"  # comment
"""long
for
""" + printer
'''


@pytest.fixture
def editor(qtbot):
    result = CodeEditor()
    qtbot.addWidget(result)
    result.resize(600, 400)
    result.show()
    return result


def color_of(editor, line, word):
    block = editor.document().findBlockByNumber(line)
    at = len(block.text()[: block.text().index(word)].encode("utf-16-le")) // 2
    for part in block.layout().formats():
        if part.start <= at < part.start + part.length:
            return part.format.foreground().color()
    return None


@pytest.mark.parametrize("line, word, color", [
    (0, "#", theme.MUTED), (0, "for print", theme.MUTED),
    (1, "let", theme.PURPLE), (1, "list", theme.BLUE), (1, "int", theme.BLUE),
    (1, "72", theme.GREEN), (1, "scores", None),
    (2, "for", theme.PINK), (2, "in ", theme.PINK), (3, "if", theme.PINK),
    (4, "print", theme.RED), (4, "# not", theme.GREEN), (4, "s)", None),
    (5, "# comment", theme.MUTED),
    (7, "for", theme.GREEN), (8, "printer", None),
])
def test_highlighter_colors(editor, line, word, color):
    editor.setPlainText(SAMPLE)
    assert color_of(editor, line, word) == (None if color is None else QColor(color))


def test_only_ramen_files_are_colored(editor, tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("let x = 1\n")
    editor.load(path)
    assert color_of(editor, 0, "let") is None


def test_tab_and_backspace_use_four_spaces(editor, qtbot):
    qtbot.keyClick(editor, Qt.Key.Key_Tab)
    qtbot.keyClicks(editor, "ab")
    qtbot.keyClick(editor, Qt.Key.Key_Tab)
    assert editor.text() == "    ab  "
    editor.setPlainText("        x")
    editor.moveCursor(QTextCursor.MoveOperation.StartOfBlock)
    editor.setTextCursor(editor.document().find("x"))
    editor.moveCursor(QTextCursor.MoveOperation.Left)
    qtbot.keyClick(editor, Qt.Key.Key_Backspace)
    assert editor.text() == "    x"


def test_enter_keeps_the_indent_and_adds_one_after_a_colon(editor, qtbot):
    qtbot.keyClicks(editor, "for s in x:")
    qtbot.keyClick(editor, Qt.Key.Key_Return)
    qtbot.keyClicks(editor, "a")
    qtbot.keyClick(editor, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
    qtbot.keyClicks(editor, "b")
    assert editor.text() == "for s in x:\n    a\n    b"


def test_tab_and_shift_tab_move_selected_lines(editor, qtbot):
    editor.setPlainText("a\nb\nc")
    editor.selectAll()
    qtbot.keyClick(editor, Qt.Key.Key_Tab)
    assert editor.text() == "    a\n    b\n    c"
    qtbot.keyClick(editor, Qt.Key.Key_Backtab)
    assert editor.text() == "a\nb\nc"


def test_select_line_and_go_to_line(editor):
    editor.setPlainText("one\ntwo\nthree")
    editor.go_to_line(2)
    editor.select_line()
    assert editor.textCursor().selectedText() == "two\u2029"
    editor.select_line()
    assert editor.textCursor().selectedText() == "two\u2029three"
    editor.go_to_line(99)
    assert editor.textCursor().blockNumber() == 2


def test_lines_have_the_height_of_the_design(editor):
    editor.setPlainText("a\nb")
    assert editor.blockBoundingRect(editor.document().firstBlock()).height() == 30
    second = editor.document().findBlockByNumber(1)
    assert editor.blockBoundingGeometry(second).top() == 30
    assert editor.gutter.width() == 54


@pytest.mark.parametrize("data", [
    "let x = 1\n# héllo ñ 日本語 🍜\n".encode(),
    b"a\r\nb\r\n",
    files.BOM + b"a\n",
    "a\u00a0b".encode(),
])
def test_open_and_save_keep_every_byte(editor, tmp_path, data):
    path = tmp_path / "a.rmn"
    path.write_bytes(data)
    editor.load(path)
    assert not editor.is_modified()
    path.write_bytes(b"")
    editor.save()
    assert path.read_bytes() == data


def test_a_file_that_is_not_text_is_refused(editor, tmp_path):
    path = tmp_path / "a.bin"
    path.write_bytes(b"\xff\xfe\x00")
    editor.setPlainText("keep")
    with pytest.raises(files.FileError):
        editor.load(path)
    assert editor.text() == "keep" and editor.path is None


def test_pyimport_has_a_color(editor):
    editor.setPlainText("pyimport math\n")
    assert color_of(editor, 0, "pyimport") == QColor(theme.PINK)
