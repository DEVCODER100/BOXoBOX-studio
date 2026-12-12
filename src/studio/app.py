"""Start BOXoBOX Studio."""

import argparse
import os
import sys

from PySide6.QtCore import QLoggingCategory, QSettings
from PySide6.QtWidgets import QApplication

from . import icons, theme
from .main_window import MainWindow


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


def save_screenshot(app: QApplication, window: MainWindow, path: str) -> bool:
    window.setFixedSize(theme.WINDOW_WIDTH, theme.WINDOW_HEIGHT)
    window.show()
    app.processEvents()
    return window.grab().save(path, "PNG")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="boxobox-studio", description=__doc__)
    parser.add_argument(
        "--screenshot",
        metavar="PATH",
        help=f"save the window as a {theme.WINDOW_WIDTH}x{theme.WINDOW_HEIGHT} PNG and exit",
    )
    args = parser.parse_args(argv)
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
    window.check_tools()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
