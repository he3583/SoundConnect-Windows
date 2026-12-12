"""Shared visual language: frosted glass, ink and Sony blue, light and dark.

Colours are no longer constants.  ``INK``/``BLUE``/... stay for callers that
only need an icon colour at build time, but anything that repaints must read
``THEME.theme`` so a light/dark switch needs no widget rebuild.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QLabel

from .backdrop import GlassSurface
from .theme import THEME, pill_colors, stylesheet

# Build-time defaults; live values come from THEME.theme.
INK = "#15202D"
MUTED = "#69788C"
BLUE = "#1677FF"
BLUE_DARK = "#0A5FD6"
TEAL = "#36BBAA"
BORDER = "#D8E1EC"


def asset_path(*parts: str) -> str:
    import sys
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return str(base / "assets" / Path(*parts))


def svg_icon(name: str, color: str | None = None, size: int = 20) -> QIcon:
    """Render an ICONS entry; ``color`` defaults to the live theme ink."""
    if color is None:
        color = THEME.theme.ink
    source = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="1.7" stroke-linecap="round" '
        f'stroke-linejoin="round">{ICONS[name]}</svg>'
    )
    pix = QPixmap(size * 2, size * 2)
    pix.fill(Qt.transparent)
    renderer = QSvgRenderer(source.encode())
    painter = QPainter(pix)
    renderer.render(painter)
    painter.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)


ICONS = {
    "home": '<path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/>',
    "sound": '<path d="M11 5 6 9H2v6h4l5 4z"/><path d="M15 8a6 6 0 0 1 0 8m3-11a10 10 0 0 1 0 14"/>',
    "sliders": '<path d="M4 3v4m0 4v10M12 3v10m0 4v4M20 3v2m0 4v12M1 7h6m2 10h6m2-12h6"/>',
    "sparkle": '<path d="m12 3 2.4 6.6L21 12l-6.6 2.4L12 21l-2.4-6.6L3 12l6.6-2.4z"/><path d="m20 2 .6 1.4L22 4l-1.4.6L20 6l-.6-1.4L18 4l1.4-.6z"/>',
    "settings": '<path d="M4 6h9m4 0h3M4 12h2m4 0h10M4 18h9m4 0h3"/><circle cx="15" cy="6" r="2"/><circle cx="8" cy="12" r="2"/><circle cx="15" cy="18" r="2"/>',
    "power": '<path d="M12 2v10"/><path d="M6.3 5.7a8 8 0 1 0 11.4 0"/>',
    "chevron": '<path d="m9 5 7 7-7 7"/>',
    "refresh": '<path d="M20 7v5h-5"/><path d="M19 12a7 7 0 1 0-2 5"/>',
    "check": '<path d="m5 12 4 4L19 6"/>',
    "music": '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
    "bluetooth": '<path d="m7 7 10 10-5 5V2l5 5L7 17"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v.2"/>',
    "shield": '<path d="M12 3 4 6v5c0 5 3 8 8 10 5-2 8-5 8-10V6z"/><path d="m9 12 2 2 4-5"/>',
    "ambient": '<path d="M3 12h3m3-6v12m6-12v12m3-9v6m3-3h.1"/>',
    "headphones": '<path d="M4 14v-2a8 8 0 0 1 16 0v2"/><rect x="3" y="12" width="4" height="8" rx="2"/><rect x="17" y="12" width="4" height="8" rx="2"/>',
    "moon": '<path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5M17.5 17.5 19 19M19 5l-1.5 1.5M6.5 17.5 5 19"/>',
    "phone": '<rect x="6" y="2" width="12" height="20" rx="3"/><path d="M11 18h2"/>',
    "ear": '<path d="M7 9a5 5 0 0 1 10 0c0 3-3 4-3 7a3 3 0 0 1-6 0"/><path d="M10 9a2 2 0 0 1 4 0"/>',
    "wave": '<path d="M3 12h2m3-7v14m4-11v8m4-12v16m4-9v2"/>',
}


class Card(GlassSurface):
    """Frosted card.  Signature kept: Card(title, subtitle, padding)."""

    def __init__(self, title: str = "", subtitle: str = "", padding: int = 20):
        super().__init__(padding=padding, radius=20, title=title, subtitle=subtitle)


class Pill(QLabel):
    """Status chip: idle / busy / ok / error, coloured by the live theme."""

    def __init__(self, text: str = ""):
        super().__init__(text)
        self.setObjectName("Pill")
        self.setAlignment(Qt.AlignCenter)
        self._state = "idle"

    def set_state(self, state: str, text: str) -> None:
        self._state = state
        self.setText(text)
        colors = pill_colors(state)
        if colors is None:
            self.setStyleSheet("")
        else:
            bg, fg = colors
            self.setStyleSheet(f"background:{bg};color:{fg};")

    def restyle(self) -> None:
        """Re-apply the current state after a theme switch."""
        self.set_state(self._state, self.text())


def apply_fonts(app: QApplication) -> None:
    font = QFont("Segoe UI Variable Text")
    font.setStyleStrategy(QFont.PreferAntialias)
    app.setFont(font)


def style() -> str:
    """Global QSS for the live theme."""
    return stylesheet(THEME.theme)


STYLE = style()
