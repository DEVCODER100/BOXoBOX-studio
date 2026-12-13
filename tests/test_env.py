"""The programs we start must get the user's own environment, not the packed app's."""

import sys
from pathlib import Path

import pytest

from studio.tools import env
from studio.tools.runner import Runner


@pytest.fixture
def packed(tmp_path, monkeypatch):
    """As if running from the packed app in this folder."""
    folder = tmp_path / "app"
    folder.mkdir()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(folder / "boxobox-studio"))
    return folder


def test_from_source_nothing_changes():
    given = {"LD_LIBRARY_PATH": "/x", "QT_PLUGIN_PATH": "/y"}
    assert env.child_environment("/usr/bin/true", given) == given


def test_the_original_library_path_comes_back(packed):
    given = {"LD_LIBRARY_PATH": f"{packed}/_internal:/mine", "LD_LIBRARY_PATH_ORIG": "/mine"}
    assert env.child_environment("/usr/bin/true", given) == {"LD_LIBRARY_PATH": "/mine"}


def test_no_library_path_before_means_none_after(packed):
    given = {"LD_LIBRARY_PATH": f"{packed}/_internal"}
    assert env.child_environment("/usr/bin/true", given) == {}


def test_the_app_own_variables_are_removed(packed):
    given = {
        "_PYI_APPLICATION_HOME_DIR": f"{packed}/_internal",
        "_PYI_PARENT_PROCESS_LEVEL": "1",
        "_MEIPASS2": "/x",
        "QT_PLUGIN_PATH": f"{packed}/_internal/PySide6/plugins",
        "XDG_DATA_DIRS": f"{packed}/_internal/share:/usr/share",
        "PATH": "/usr/bin",
        "NAME": f"{packed}-other/x",  # only a similar name: kept
        "URL": "https://example.org",
    }
    assert env.child_environment("/usr/bin/true", given) == {
        "XDG_DATA_DIRS": "/usr/share",
        "PATH": "/usr/bin",
        "NAME": f"{packed}-other/x",
        "URL": "https://example.org",
    }


def test_only_the_bundled_compiler_gets_the_bundled_zig(packed):
    bundled = packed / env.COMPILER
    mine = {"RAMEN_ZIG": "/my/zig"}
    assert env.child_environment(bundled, mine)["RAMEN_ZIG"] == str(packed / env.ZIG)
    assert env.child_environment("/usr/bin/boxobox", mine)["RAMEN_ZIG"] == "/my/zig"
    assert "RAMEN_ZIG" not in env.child_environment("/usr/bin/ramen", {})


def test_a_started_program_really_gets_it(packed, monkeypatch, qtbot):
    python = Path(sys.base_prefix) / "bin" / "python3"  # sys.executable is faked above
    monkeypatch.setenv("LD_LIBRARY_PATH", f"{packed}/_internal")
    monkeypatch.delenv("LD_LIBRARY_PATH_ORIG", raising=False)
    monkeypatch.setenv("_PYI_APPLICATION_HOME_DIR", "x")
    runner, texts = Runner(), []
    runner.output.connect(texts.append)
    with qtbot.waitSignal(runner.finished, timeout=20000):
        runner.start(python, ["-c", "import os; print(sorted(k for k in os.environ "
                                    "if k.startswith(('LD_LIB', '_PYI'))))"], report=False)
    assert "".join(texts).strip() == "[]"
