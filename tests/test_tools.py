"""The order in which ramen and boxobox are looked for."""

import sys
from pathlib import Path

import pytest

from studio.tools import env
from studio.tools.config import Tools, default_path


def program(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n", "utf-8")
    path.chmod(0o755)
    return path


@pytest.fixture
def home(tmp_path, monkeypatch):
    """An empty home, and a PATH with only the folder `bin` in it."""
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setenv("HOME", str(folder))
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    return folder


def test_ramen_local_bin_then_path_then_projects(home, tmp_path):
    tools = Tools()
    old = program(default_path("ramen"))
    assert tools.path("ramen") == old
    on_path = program(tmp_path / "bin" / "ramen")
    assert tools.path("ramen") == on_path
    local = program(home / ".local" / "bin" / "ramen")
    assert tools.path("ramen") == local
    tools.set_path("ramen", str(old))  # the user's own choice wins over all
    assert tools.path("ramen") == old


def test_a_file_that_cannot_run_is_passed_over(home, tmp_path):
    program(home / ".local" / "bin" / "ramen").chmod(0o644)
    on_path = program(tmp_path / "bin" / "ramen")
    assert Tools().path("ramen") == on_path


def test_a_relative_path_entry_is_not_trusted(home, tmp_path, monkeypatch):
    program(tmp_path / "ramen")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", ".")
    assert Tools().path("ramen") == home / ".local" / "bin" / "ramen"


def test_from_source_boxobox_is_the_projects_one(home, tmp_path):
    program(tmp_path / "bin" / "boxobox")  # not part of the order
    assert Tools().path("boxobox") == default_path("boxobox")


def test_the_packed_app_prefers_its_own_compiler(home, tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "app" / "boxobox-studio"))
    old = program(default_path("boxobox"))
    assert Tools().path("boxobox") == old  # nothing bundled: fall back
    bundled = program(tmp_path / "app" / env.COMPILER)
    assert Tools().path("boxobox") == bundled
    tools = Tools()
    tools.set_path("boxobox", str(old))
    assert tools.path("boxobox") == old


def test_the_message_lists_where_it_looked(home):
    text = Tools().problem("ramen")
    assert str(home / ".local" / "bin" / "ramen") in text and str(default_path("ramen")) in text
