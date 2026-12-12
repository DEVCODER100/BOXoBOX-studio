"""Search in all files of the opened folder."""

import pytest

from studio import search

LIMIT = 20_000  # ms


@pytest.fixture
def folder(tmp_path):
    root = tmp_path / "project"
    (root / "sub").mkdir(parents=True)
    (root / "main.rmn").write_text("let total = 1\n# Total again, total\nprint(total)\n", "utf-8")
    (root / "sub" / "notes.md").write_bytes(b"\xef\xbb\xbfthe TOTAL\r\nnothing\r\n")
    for skipped in (".git", ".venv", "build", "sub/build"):
        (root / skipped).mkdir()
        (root / skipped / "x.rmn").write_text("total", "utf-8")
    (root / "large.txt").write_text("total\n" * (search.MAX_BYTES // 6 + 10), "utf-8")
    (root / "binary.bin").write_bytes(b"total\0total")
    (root / "latin.txt").write_bytes(b"total \xff")
    return root


@pytest.fixture
def searching(make_window, folder, qtbot):
    window = make_window()
    window.open_folder(folder)
    window.actions_by_id["view.search"].trigger()
    panel = window.sidebar.search

    def run(query):
        panel.input.setText(query)
        panel.input.returnPressed.emit()
        qtbot.waitUntil(lambda: not panel.busy(), timeout=LIMIT)
        tree = panel.tree
        return {
            tree.topLevelItem(i).text(0): [
                tree.topLevelItem(i).child(j).text(0)
                for j in range(tree.topLevelItem(i).childCount())
            ]
            for i in range(tree.topLevelItemCount())
        }

    return window, panel, run


def test_every_file_except_skipped_large_and_binary_ones(searching):
    _, panel, run = searching
    assert panel.isVisible()
    assert run("total") == {
        "main.rmn": ["1: let total = 1", "2: # Total again, total", "3: print(total)"],
        "sub/notes.md": ["1: the TOTAL"],
    }
    assert panel.summary.text() == "4 lines in 2 files"
    panel.match_case.setChecked(True)
    assert run("TOTAL") == {"sub/notes.md": ["1: the TOTAL"]}
    assert run("no such text") == {}
    assert panel.summary.text() == "Nothing found"


def test_a_click_opens_the_line_and_selects_the_text(searching, folder):
    window, panel, run = searching
    (folder / "emoji.rmn").write_text('x = 1\nprint("🍜 noodle")\n', "utf-8")
    run("noodle")
    panel.tree.itemClicked.emit(panel.tree.topLevelItem(0).child(0), 0)
    editor = window.editor_area.current()
    assert editor.path == folder / "emoji.rmn"
    assert editor.textCursor().selectedText() == "noodle"
    assert editor.textCursor().blockNumber() == 1


def test_unsaved_text_is_searched(searching, folder):
    window, _, run = searching
    window.actions_by_id["file.auto_save"].setChecked(False)
    window.open_path(folder / "main.rmn")
    window.editor_area.current().insertPlainText("fresh words\n")
    assert run("fresh") == {"main.rmn": ["1: fresh words"]}


def test_many_matches_stop_at_a_limit(searching, folder):
    _, panel, run = searching
    (folder / "many.txt").write_text("needle\n" * (search.MAX_MATCHES + 50), "utf-8")
    assert sum(map(len, run("needle").values())) == search.MAX_MATCHES
    assert panel.summary.text().startswith("The first 1000")


def test_without_a_folder(window):
    window.actions_by_id["view.search"].trigger()
    panel = window.sidebar.search
    panel.input.setText("x")
    panel.start()
    assert window.sidebar.message.text() == "Open a folder to search it"
    assert panel.tree.topLevelItemCount() == 0
