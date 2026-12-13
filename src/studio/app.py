"""Start BOXoBOX Studio."""

import argparse
import os
import signal
import socket
import sys
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QLoggingCategory, QSettings, QSocketNotifier
from PySide6.QtWidgets import QApplication

from . import __version__, icons, theme
from .main_window import MainWindow
from .selftest import self_test


def quiet_qt_warnings() -> None:
    """Qt 6.9+ warns "Failed to register with host portal" on some desktops.

    It is harmless: the desktop already knows which app this is.
    """
    QLoggingCategory.setFilterRules("qt.qpa.services.warning=false")


def setup_app(app: QApplication) -> None:
    """Fonts, colors and icon. The tests use this too."""
    app.setApplicationName("BOXoBOX Studio")
    app.setDesktopFileName("boxobox-studio")
    app.setStyle("Fusion")
    theme.load_fonts()
    app.setFont(theme.font())
    app.setStyleSheet(theme.stylesheet())
    app.setWindowIcon(icons.app_icon())


def close_on_signals(window: MainWindow) -> Callable[[], None]:
    """`kill`, Ctrl+C and a closed terminal close the window, instead of ending the app at once.

    So it asks about unsaved work and stops the running program. Returns what undoes this:
    keep it until then, it also holds the socket that carries the signals.
    """
    # SIGHUP does not exist on Windows. An ignored signal (nohup) stays ignored.
    names = ("SIGTERM", "SIGINT", "SIGHUP")
    wanted = [getattr(signal, name) for name in names if hasattr(signal, name)]
    wanted = [number for number in wanted if signal.getsignal(number) != signal.SIG_IGN]
    # Qt's loop does not run Python code by itself: the signal also writes to a socket
    # that Qt watches.
    read, write = socket.socketpair()
    read.setblocking(False)
    write.setblocking(False)
    before = {number: signal.signal(number, lambda *_: None) for number in wanted}
    old_fd = signal.set_wakeup_fd(write.fileno())

    def close() -> None:
        if set(read.recv(64)) & set(wanted):
            window.close()

    notifier = QSocketNotifier(read.fileno(), QSocketNotifier.Type.Read, window)
    notifier.activated.connect(lambda *_: close())

    def undo() -> None:
        notifier.setEnabled(False)
        signal.set_wakeup_fd(old_fd)
        for number, handler in before.items():
            signal.signal(number, handler)
        read.close()
        write.close()

    return undo


def save_screenshot(app: QApplication, window: MainWindow, path: str) -> bool:
    window.setFixedSize(theme.WINDOW_WIDTH, theme.WINDOW_HEIGHT)
    window.show()
    app.processEvents()
    return window.grab().save(path, "PNG")


def open_files(window: MainWindow, names: list[str]) -> None:
    """What was named on the command line, or opened from the file manager."""
    for name in names:
        path = Path(name).absolute()
        if path.is_dir():
            window.open_folder(path)
        else:
            window.open_path(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="boxobox-studio", description=__doc__)
    parser.add_argument("files", nargs="*", help="files or a folder to open")
    parser.add_argument("--version", action="version", version=f"BOXoBOX Studio {__version__}")
    parser.add_argument("--self-test", metavar="FILE", help=argparse.SUPPRESS)
    parser.add_argument(
        "--screenshot",
        metavar="PATH",
        help=f"save the window as a {theme.WINDOW_WIDTH}x{theme.WINDOW_HEIGHT} PNG and exit",
    )
    args = parser.parse_args(argv)
    if args.self_test:
        app = QCoreApplication.instance() or QCoreApplication(sys.argv[:1])
        return self_test(Path(args.self_test))
    if args.screenshot:
        # No real screen: same picture on every machine, and no window pops up.
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        os.environ["QT_SCALE_FACTOR"] = "1"

    quiet_qt_warnings()
    app = QApplication.instance() or QApplication(sys.argv[:1])
    setup_app(app)
    # A screenshot shows the empty app, and leaves what is remembered alone.
    settings = None if args.screenshot else QSettings("boxobox-studio", "boxobox-studio")
    window = MainWindow(settings)

    if args.screenshot:
        if save_screenshot(app, window, args.screenshot):
            return 0
        print(f"Could not save the screenshot to {args.screenshot}", file=sys.stderr)
        return 1

    screen = app.primaryScreen().availableGeometry()
    window.resize(min(theme.WINDOW_WIDTH, screen.width()), min(theme.WINDOW_HEIGHT, screen.height()))
    window.show()
    window.restore_session()
    open_files(window, args.files)
    window.check_tools()
    undo = close_on_signals(window)
    try:
        return app.exec()
    finally:
        undo()


if __name__ == "__main__":
    sys.exit(main())
