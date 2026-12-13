"""The runner and the tool paths, without ramen: a small Python script stands in."""

import sys
from pathlib import Path

from studio.tools.config import Tools, default_path
from studio.tools.runner import ReportSplitter, Runner

REPORT = '{"ok": true, "file": "a.rmn", "errors": []}\n'


def split(*chunks):
    splitter = ReportSplitter()
    shown = "".join(splitter.feed(c) for c in chunks)
    rest, report = splitter.finish()
    return shown + rest, report


def test_report_is_kept_back_however_the_output_is_cut():
    whole = "one\ntwo\n" + REPORT
    for cut in range(len(whole)):
        assert split(whole[:cut], whole[cut:]) == ("one\ntwo\n", {"ok": True, "file": "a.rmn", "errors": []})


def test_prompts_and_look_alikes_are_shown():
    splitter = ReportSplitter()
    assert splitter.feed("Name? ") == "Name? "  # no newline, shown at once
    assert splitter.feed('{"ok": 1}') == '{"ok": 1}'  # not at the start of a line
    assert split('{"ok": 1}\n', "more\n") == ('{"ok": 1}\nmore\n', None)
    assert split("{a}\n") == ("{a}\n", None)


def test_missing_or_broken_report():
    assert split("text\n") == ("text\n", None)
    assert split('text\n{"ok": tr') == ('text\n{"ok": tr', None)


def run(qtbot, code, **kwargs):
    runner = Runner()
    texts = []
    runner.output.connect(texts.append)
    with qtbot.waitSignal(runner.finished, timeout=20000) as done:
        runner.start(Path(sys.executable), ["-c", code], **kwargs)
    return done.args[0], "".join(texts)


def test_output_errors_and_folder(qtbot, tmp_path):
    result, text = run(qtbot, "import os,sys;print(os.getcwd());print('é', file=sys.stderr);sys.exit(3)",
                       cwd=tmp_path)
    assert (result.exit_code, result.report, result.stopped) == (3, None, False)
    assert str(tmp_path) in text and "é" in text


def test_program_that_cannot_start(qtbot, tmp_path):
    runner = Runner()
    with qtbot.waitSignal(runner.finished, timeout=20000) as done:
        runner.start(tmp_path / "nothing", [])
    assert done.args[0].start_error and not runner.is_running()


def alive(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().split(") ")[1][0] != "Z"
    except (FileNotFoundError, ProcessLookupError):  # both mean it is gone
        return False


def test_stop_kills_the_whole_group(qtbot):
    runner = Runner()
    texts = []
    runner.output.connect(texts.append)
    code = ("import subprocess,sys,time;"
            "c=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)']);"
            "print(c.pid);time.sleep(60)")
    runner.start(Path(sys.executable), ["-c", code])
    qtbot.waitUntil(lambda: "\n" in "".join(texts), timeout=20000)
    child = int("".join(texts))
    assert alive(child)
    with qtbot.waitSignal(runner.finished, timeout=10000) as done:
        runner.stop()
    assert done.args[0].stopped
    qtbot.waitUntil(lambda: not alive(child), timeout=10000)


def test_paths(tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert default_path("ramen", "linux").parts[-4:] == ("ramen-lang", ".venv", "bin", "ramen")
    assert default_path("boxobox", "win32").parts[-3:] == (".venv", "Scripts", "boxobox.exe")
    tools = Tools()
    tools.set_path("ramen", str(tmp_path / "missing"))
    assert "was not found" in tools.problem("ramen") and str(tmp_path) in tools.problem("ramen")
    tools.set_path("ramen", "")
    # Nothing is installed in this empty home: the first place that is looked at.
    assert tools.path("ramen") == home / ".local" / "bin" / "ramen"


def test_chosen_path_is_remembered(tmp_path):
    from PySide6.QtCore import QSettings

    store = str(tmp_path / "s.ini")
    settings = QSettings(store, QSettings.Format.IniFormat)
    Tools(settings).set_path("boxobox", "/somewhere/boxobox")
    settings.sync()
    assert Tools(QSettings(store, QSettings.Format.IniFormat)).path("boxobox") == Path("/somewhere/boxobox")
