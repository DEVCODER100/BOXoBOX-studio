import subprocess
import sys

from PySide6.QtGui import QFontInfo, QImage
from PySide6.QtWidgets import QPushButton

from studio import theme


def test_window_opens(window):
    assert window.isVisible()
    assert window.windowTitle() == "BOXoBOX Studio"
    assert not window.windowIcon().isNull()


def test_sizes_match_the_design(window):
    assert window.activity_bar.width() == 62  # 60 inside the border
    assert window.sidebar.width() == 226  # 200 inside padding and border
    assert window.right_panel.width() == 290
    assert window.output_panel.height() == 212  # 190 inside padding and border
    assert window.status_line.height() == 34
    assert window.main_splitter.handleWidth() == 10
    assert window.center_splitter.handleWidth() == 10
    assert window.sidebar.mapTo(window, window.sidebar.rect().topLeft()).toTuple() == (82, 46)


def test_bundled_fonts_are_used(styled_app):
    assert QFontInfo(theme.font()).family() == "Figtree"
    assert QFontInfo(theme.font(family=theme.CODE_FONT)).family() == "JetBrains Mono"
    for name in ("figtree-LICENSE.txt", "jetbrains-mono-LICENSE.txt"):
        assert (theme.ASSETS / "fonts" / name).is_file()


def test_colors():
    assert (theme.BACKGROUND, theme.PANEL, theme.RAISED, theme.BORDER) == (
        "#17151C", "#1C1A22", "#26232E", "#302C39")
    assert (theme.TEXT, theme.MUTED, theme.GREEN, theme.PURPLE) == (
        "#DEDBE6", "#948FA0", "#8FD6AE", "#B9A4F0")
    assert (theme.PINK, theme.RED, theme.BLUE, theme.RADIUS) == ("#E89AC4", "#E88590", "#86BFE8", 6)


def test_run_is_the_only_filled_button(window):
    filled = [b for b in window.findChildren(QPushButton) if b.property("kind") == "run"]
    assert filled == [window.run_button]
    assert not window.stop_button.isEnabled()  # nothing is running


def test_nothing_claims_to_have_passed(window):
    """No tick or zero-error count before anything has really been checked."""
    assert all("✓" not in step.text() for step in window.status_line.steps.values())
    assert window.status_bar.problems.text() == "Not checked"


def test_screenshot_option(tmp_path):
    path = tmp_path / "shot.png"
    done = subprocess.run(
        [sys.executable, "-m", "studio.app", "--screenshot", str(path)],
        capture_output=True, text=True, timeout=60,
    )
    assert done.returncode == 0, done.stderr
    assert QImage(str(path)).size().toTuple() == (1440, 900)


def test_screenshot_to_a_bad_path_fails(tmp_path):
    done = subprocess.run(
        [sys.executable, "-m", "studio.app", "--screenshot", str(tmp_path / "no" / "x.png")],
        capture_output=True, text=True, timeout=60,
    )
    assert done.returncode == 1
    assert "Could not save" in done.stderr
