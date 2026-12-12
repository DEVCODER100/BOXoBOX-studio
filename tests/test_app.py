from PySide6.QtCore import QLoggingCategory

from studio.app import quiet_qt_warnings


def test_the_portal_warning_is_silenced():
    quiet_qt_warnings()
    try:
        assert not QLoggingCategory(b"qt.qpa.services").isWarningEnabled()
    finally:
        QLoggingCategory.setFilterRules("")
