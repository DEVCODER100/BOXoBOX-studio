"""Small line icons, drawn from SVG so they can take any theme color."""

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from . import theme

# Each entry: (viewBox size, stroke width or None for a filled shape, SVG body)
_SHAPES = {
    "explorer": (24, 1.8, '<path d="M8 3h8l4 4v10H8z"/><path d="M8 7H4v14h11v-4"/>'),
    "search": (24, 1.8, '<circle cx="10" cy="10" r="6"/><path d="M15 15l5 5"/>'),
    "source_control": (
        24,
        1.8,
        '<circle cx="7" cy="5" r="2"/><circle cx="7" cy="19" r="2"/>'
        '<circle cx="17" cy="9" r="2"/><path d="M7 7v10M17 11c0 4-6 3-10 6"/>',
    ),
    "run": (24, 1.8, '<path d="M7 4l12 8-12 8z"/>'),
    "play": (10, None, '<path d="M1 0l9 5-9 5z"/>'),
    "stop": (10, None, '<rect x="1" y="1" width="8" height="8" rx="1"/>'),
    "chevron_up": (12, 1.4, '<path d="M2.5 7.5L6 4l3.5 3.5"/>'),
    "chevron_right": (12, 1.4, '<path d="M4.5 2.5L8 6l-3.5 3.5"/>'),
    "chevron_down": (12, 1.4, '<path d="M2.5 4.5L6 8l3.5-3.5"/>'),
}


def pixmap(name: str, color: str, size: int, scale: float = 2.0) -> QPixmap:
    box, stroke, body = _SHAPES[name]
    paint = (
        f'fill="{color}" stroke="none"'
        if stroke is None
        else f'fill="none" stroke="{color}" stroke-width="{stroke}"'
    )
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {box} {box}" {paint}>{body}</svg>'
    return _render(QSvgRenderer(QByteArray(svg.encode())), size, scale)


def icon(name: str, color: str, size: int, disabled: str = theme.DISABLED) -> QIcon:
    result = untinted(pixmap(name, color, size))
    result.addPixmap(pixmap(name, disabled, size), QIcon.Mode.Disabled)
    return result


def logo_pixmap(size: int, scale: float = 2.0) -> QPixmap:
    return _render(QSvgRenderer(str(theme.LOGO)), size, scale)


def ramen_icon(size: int) -> QIcon:
    """The noodle bowl, for .rmn files."""
    return untinted(_render(QSvgRenderer(str(theme.RAMEN_LOGO)), size, 2.0))


def untinted(picture: QPixmap) -> QIcon:
    """An icon that keeps its colors on a selected row."""
    result = QIcon(picture)
    result.addPixmap(picture, QIcon.Mode.Selected)
    return result


def app_icon() -> QIcon:
    result = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        result.addPixmap(logo_pixmap(size, 1.0))
    return result


def _render(renderer: QSvgRenderer, size: int, scale: float) -> QPixmap:
    result = QPixmap(round(size * scale), round(size * scale))
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    renderer.render(painter, QRectF(0, 0, result.width(), result.height()))
    painter.end()
    result.setDevicePixelRatio(scale)
    return result
