"""The setup screen without RAMEN, and the version warning."""

import sys
from pathlib import Path

import pytest
from PySide6.QtCore import Qt

from studio.tools.config import found_path
from studio.versions import mismatch

LIMIT = 20000


def script(path: Path, line: str) -> str:
    path.write_text(f'#!/bin/sh\necho "{line}"\n', "utf-8")
    path.chmod(0o755)
    return str(path)


@pytest.fixture
def without_ramen(make_window, tmp_path):
    window = make_window()
    window.tools.set_path("ramen", str(tmp_path / "ramen"))
    window.check_tools()
    return window


def shown(window):
    return window.editor_area.stack.currentWidget()


def test_the_setup_screen_replaces_the_error_box(without_ramen):
    area = without_ramen.editor_area
    assert shown(without_ramen) is area.setup_page
    assert without_ramen.errors == []
    text = " ".join(step.text() for step in area.setup_page.steps)
    assert "https://github.com/DEVCODER100/ramen-lang/releases" in text
    assert "ramen-linux.tar.gz" in text and "./install.sh" in text
    assert "was not found" in area.setup_page.problem.text()


def test_editing_still_works_without_ramen(without_ramen, qtbot, tmp_path):
    window = without_ramen
    area = window.editor_area
    path = tmp_path / "a.rmn"
    path.write_text("", "utf-8")
    assert window.open_path(path)
    assert shown(window) is area.current() and area.setup_banner.isVisible()
    qtbot.keyClicks(area.current(), "print(1)")
    window.save_current()
    assert path.read_text("utf-8") == "print(1)"

    area.setup_button.click()
    assert shown(window) is area.setup_page and not area.setup_banner.isVisible()
    area.tabs.tabBarClicked.emit(0)  # the tab of the file leads back
    assert shown(window) is area.current()


def test_check_again(without_ramen, qtbot, tmp_path):
    window = without_ramen
    area = window.editor_area
    area.setup_page.check_button.click()
    assert area.ramen_missing and shown(window) is area.setup_page
    assert window.status_bar.note.text() == "RAMEN was not found yet"

    (tmp_path / "ramen").symlink_to(found_path("ramen"))  # "installed" now
    area.setup_page.check_button.click()
    assert not area.ramen_missing and shown(window) is not area.setup_page
    assert window.status_bar.note.text() == "RAMEN was found"
    qtbot.waitUntil(lambda: "ramen" in window.versions.lines, timeout=LIMIT)


def test_only_the_first_two_numbers_count():
    assert mismatch("RAMEN 0.9.1", "BOXoBOX (compiles RAMEN 0.9.0)") is None
    assert "RAMEN 0.10" in mismatch("RAMEN 0.10.0", "BOXoBOX (compiles RAMEN 0.9.0)")
    assert mismatch("ramen was not found", "BOXoBOX (compiles RAMEN 0.9.0)") is None


def test_a_version_difference_is_warned_about(make_window, qtbot, tmp_path):
    window = make_window()
    window.tools.set_path("ramen", script(tmp_path / "ramen", "RAMEN 0.10.0"))
    window.tools.set_path("boxobox", script(tmp_path / "boxobox", "BOXoBOX (compiles RAMEN 0.9.0)"))
    window.check_tools()
    qtbot.waitUntil(lambda: window.versions.warning is not None, timeout=LIMIT)
    assert window.status_bar.note.text() == window.versions.warning
    assert window.versions.warning in window.output_panel.text.toPlainText()

    window.actions_by_id["more.about"].trigger()
    qtbot.waitUntil(lambda: "Warning:" in window.about_box.text(), timeout=LIMIT)
    assert "RAMEN 0.10.0" in window.about_box.text()
    window.about_box.close()


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="xdg-open")
def test_the_link_opens_with_xdg_open(qtbot, tmp_path, monkeypatch):
    from studio.panels.setup_page import RELEASES, open_url

    opened = tmp_path / "opened"
    opener = tmp_path / "xdg-open"
    opener.write_text(f'#!/bin/sh\nprintf %s "$1" > "{opened}"\n', "utf-8")
    opener.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    open_url(RELEASES)
    qtbot.waitUntil(lambda: opened.is_file() and opened.read_text("utf-8") == RELEASES, timeout=LIMIT)


def test_about_shows_the_compiler_version(make_window, qtbot, tmp_path):
    window = make_window()
    folder = tmp_path / "compiler"
    folder.mkdir()
    release = "boxobox-compiler 0.2.0, compiles RAMEN 0.9.1 (ramen-lang abc)\n"
    (folder / "BOXOBOX_RELEASE").write_text(release, "utf-8")
    window.tools.set_path("boxobox", script(folder / "boxobox", "BOXoBOX (compiles RAMEN 0.9.1)"))
    window.actions_by_id["more.about"].trigger()
    line = "BOXoBOX (compiles RAMEN 0.9.1), compiler version 0.2.0"
    qtbot.waitUntil(lambda: line in window.about_box.text().splitlines(), timeout=LIMIT)
    window.about_box.close()
