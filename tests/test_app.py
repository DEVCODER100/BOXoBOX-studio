import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QLoggingCategory

from studio.app import close_on_signals, quiet_qt_warnings


def test_the_portal_warning_is_silenced():
    quiet_qt_warnings()
    try:
        assert not QLoggingCategory("qt.qpa.services").isWarningEnabled()
    finally:
        QLoggingCategory.setFilterRules("")


@pytest.mark.skipif(os.name != "posix", reason="sends POSIX signals")
def test_a_kill_signal_closes_the_window_and_asks_about_unsaved_work(make_window, tmp_path, qtbot):
    path = tmp_path / "main.rmn"
    path.write_text("print(1)\n", "utf-8")
    window = make_window()
    window.actions_by_id["file.auto_save"].setChecked(False)
    assert window.open_path(path)
    window.editor_area.current().insertPlainText("# new\n")
    undo = close_on_signals(window)
    try:
        window.answer = "cancel"
        os.kill(os.getpid(), signal.SIGTERM)
        qtbot.waitUntil(lambda: window.asked == ["main.rmn"], timeout=5000)
        assert window.isVisible() and path.read_text("utf-8") == "print(1)\n"
        window.answer = "save"
        os.kill(os.getpid(), signal.SIGTERM)
        qtbot.waitUntil(lambda: not window.isVisible(), timeout=5000)
        assert path.read_text("utf-8") == "# new\nprint(1)\n"
    finally:
        undo()


def catches_sigterm(pid: int) -> bool:
    status = Path(f"/proc/{pid}/status").read_text()
    mask = next(line for line in status.splitlines() if line.startswith("SigCgt:"))
    return bool(int(mask.split()[1], 16) & (1 << (signal.SIGTERM - 1)))


@pytest.mark.skipif(not Path("/proc/self/status").exists(), reason="reads /proc")
def test_the_app_ends_in_order_when_killed(tmp_path):
    environment = os.environ | {"QT_QPA_PLATFORM": "offscreen", "XDG_CONFIG_HOME": str(tmp_path)}
    app = subprocess.Popen([sys.executable, "-m", "studio.app"], env=environment,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        end = time.monotonic() + 30
        while not catches_sigterm(app.pid):  # it is started up
            assert time.monotonic() < end and app.poll() is None
            time.sleep(0.05)
        app.terminate()
        assert app.wait(timeout=20) == 0  # not -15: it closed its window and ended
    finally:
        app.kill()


def test_files_and_folders_from_the_command_line(make_window, tmp_path, monkeypatch):
    from studio.app import open_files

    (tmp_path / "a b.rmn").write_text("print(1)\n", "utf-8")
    (tmp_path / "sub").mkdir()
    monkeypatch.chdir(tmp_path)
    window = make_window()
    open_files(window, ["a b.rmn", str(tmp_path / "sub"), "missing.rmn"])
    assert window.editor_area.current().path == tmp_path / "a b.rmn"
    assert window.folder == tmp_path / "sub"
    assert "missing.rmn" in window.errors[-1]


def test_the_self_test_builds_and_runs(examples, capfd):
    from studio.app import main

    assert main(["--self-test", str(examples / "compiled.rmn")]) == 0
    assert capfd.readouterr().out.count("255") == 2  # ramen run, then the built program
    assert main(["--self-test", str(examples / "compiled_error.rmn")]) == 1
