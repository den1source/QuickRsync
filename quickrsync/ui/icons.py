"""Логотип и перекрашиваемые иконки интерфейса QuickRsync."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .theme import APP_ICON


_PATHS = {
    "folder": '<path d="M3 18V6a2 2 0 0 1 2-2h4l2 3h7a2 2 0 0 1 2 2v2'
    'M3 18l3-7h16l-3 8H4a1 1 0 0 1-1-1Z"/>',
    "copy": '<rect x="8" y="8" width="12" height="12" rx="2"/>'
    '<path d="M5 16a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2"/>',
    "settings": '<path d="m10 3-.5 2.5-1.7 1-2.4-.8-2 3.5L5.3 11v2l-1.9 1.8'
    ' 2 3.5 2.4-.8 1.7 1L10 21h4l.5-2.5 1.7-1 2.4.8 2-3.5-1.9-1.8v-2'
    'l1.9-1.8-2-3.5-2.4.8-1.7-1L14 3Z"/><circle cx="12" cy="12" r="3"/>',
    "play": '<path d="m7 4 13 8-13 8Z" fill="currentColor"/>',
    "stop": '<rect x="5" y="5" width="14" height="14" rx="2" fill="currentColor"/>',
    "trash": '<path d="M4 6h16m-10 0V3h4v3M6 6l1 14h10l1-14m-8 4v6m4-6v6"/>',
    "left": '<path d="m14 6-6 6 6 6"/>',
    "right": '<path d="m10 6 6 6-6 6"/>',
    "up": '<path d="m6 14 6-6 6 6"/>',
    "clear": '<path d="m6 6 12 12M6 18 18 6"/>',
}


def app_icon() -> QIcon:
    return QIcon(APP_ICON)


def themed_icon(
    name: str, color: str, size: int, *, disabled_color: str | None = None
) -> QIcon:
    icon = QIcon()
    colors = {QIcon.Mode.Normal: color}
    if disabled_color is not None:
        colors[QIcon.Mode.Disabled] = disabled_color
    for mode, stroke in colors.items():
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
            f'color="{stroke}" fill="none" stroke="{stroke}" '
            'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            f"{_PATHS[name]}</svg>"
        )
        renderer = QSvgRenderer(svg.encode("utf-8"))
        for scale in (1, 2, 3):
            pixmap = QPixmap(size * scale, size * scale)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            renderer.render(painter)
            painter.end()
            pixmap.setDevicePixelRatio(scale)
            icon.addPixmap(pixmap, mode)
    return icon
