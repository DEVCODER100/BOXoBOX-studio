import pytest
from PySide6.QtCore import Qt

from studio import icons


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "main.rmn").write_text("print(1)\n")
    (tmp_path / "README.md").write_text("hi\n")
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "helpers.rmn").write_text("x\n")
    (tmp_path / ".hidden").write_text("")
    return tmp_path


@pytest.fixture
def window(make_window, folder, qtbot):
    result = make_window()
    result.open_folder(folder)
    explorer = result.sidebar.explorer
    qtbot.waitUntil(lambda: explorer.model.rowCount(explorer.tree.rootIndex()) == 3)
    return result


def index(window, path):
    return window.sidebar.explorer.model.index(str(path))


def click(window, qtbot, path):
    tree = window.sidebar.explorer.tree
    at = index(window, path)
    qtbot.waitUntil(lambda: not tree.visualRect(at).isEmpty())
    qtbot.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=tree.visualRect(at).center())


def test_before_a_folder_is_open(make_window):
    window = make_window()
    assert window.sidebar.message.isVisible()
    assert window.sidebar.message.text() == "No folder open"
    assert not window.sidebar.explorer.isVisible()


def test_the_tree_shows_the_folder(window, folder):
    explorer = window.sidebar.explorer
    assert explorer.isVisible() and explorer.name.text() == folder.name
    model, root = explorer.model, explorer.tree.rootIndex()
    names = [model.index(row, 0, root).data() for row in range(model.rowCount(root))]
    assert names[0] == "lib" and sorted(names[1:]) == ["README.md", "main.rmn"]


def picture(icon):
    return icon.pixmap(14, 14).toImage()


def test_rmn_files_have_the_noodle_bowl(window, folder):
    def icon_of(name):
        return index(window, folder / name).data(Qt.ItemDataRole.DecorationRole)

    assert picture(icon_of("main.rmn")) == picture(icons.ramen_icon(14))
    assert picture(icon_of("README.md")) != picture(icons.ramen_icon(14))


def test_selecting_a_row_does_not_tint_the_bowl(window):
    bowl = icons.ramen_icon(14)
    selected = bowl.pixmap(14, 14, bowl.Mode.Selected).toImage()
    assert selected == picture(bowl)


def test_click_opens_a_file_and_unfolds_a_folder(window, folder, qtbot):
    tree = window.sidebar.explorer.tree
    click(window, qtbot, folder / "main.rmn")
    assert window.editor_area.current().path == folder / "main.rmn"
    click(window, qtbot, folder / "lib")
    assert tree.isExpanded(index(window, folder / "lib"))
    click(window, qtbot, folder / "lib" / "helpers.rmn")
    assert window.editor_area.current().path == folder / "lib" / "helpers.rmn"
    window.editor_area.tabs.setCurrentIndex(0)
    assert tree.currentIndex() == index(window, folder / "main.rmn")


def test_search_view_hides_the_tree(window):
    window.actions_by_id["view.search"].trigger()
    assert not window.sidebar.explorer.isVisible() and window.sidebar.message.isVisible()
    window.actions_by_id["view.explorer"].trigger()
    assert window.sidebar.explorer.isVisible()
