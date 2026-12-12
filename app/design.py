"""Shared visual language: warm porcelain, ink and Sony blue."""

from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication, QGraphicsDropShadowEffect, QHBoxLayout, QLabel,
    QSizePolicy, QVBoxLayout, QWidget,
)

INK = "#1D2733"
MUTED = "#738092"
BLUE = "#1677FF"
BLUE_DARK = "#075ED1"
TEAL = "#36BBAA"
BORDER = "#DCE4ED"


def asset_path(*parts: str) -> str:
    import sys
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return str(base / "assets" / Path(*parts))


def svg_icon(name: str, color: str = INK, size: int = 20) -> QIcon:
    source = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>'''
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
}


class Card(QWidget):
    def __init__(self, title: str = "", subtitle: str = "", padding: int = 20):
        super().__init__()
        self.setObjectName("Card")
        self.setAttribute(Qt.WA_StyledBackground)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(44, 69, 99, 18))
        self.setGraphicsEffect(shadow)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(padding, padding, padding, padding)
        self.layout.setSpacing(12)
        if title:
            row = QHBoxLayout()
            labels = QVBoxLayout()
            labels.setSpacing(4)
            heading = QLabel(title)
            heading.setObjectName("CardTitle")
            labels.addWidget(heading)
            if subtitle:
                sub = QLabel(subtitle)
                sub.setObjectName("Muted")
                sub.setWordWrap(True)
                labels.addWidget(sub)
            row.addLayout(labels, 1)
            self.layout.addLayout(row)
            self.header = row
        else:
            self.header = None


class Pill(QLabel):
    def __init__(self, text: str = ""):
        super().__init__(text)
        self.setObjectName("Pill")
        self.setAlignment(Qt.AlignCenter)


class Toggle(QWidget):
    from PySide6.QtCore import Signal
    toggled = Signal(bool)

    def __init__(self, text: str, detail: str = ""):
        super().__init__()
        self.checked = False
        self.setCursor(Qt.PointingHandCursor)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 4, 0, 4)
        texts = QVBoxLayout()
        texts.setSpacing(3)
        title = QLabel(text)
        title.setObjectName("BodyStrong")
        texts.addWidget(title)
        if detail:
            desc = QLabel(detail)
            desc.setObjectName("Muted")
            desc.setWordWrap(True)
            texts.addWidget(desc)
        row.addLayout(texts, 1)
        self.track = QLabel()
        self.track.setFixedSize(44, 26)
        self.knob = QLabel(self.track)
        self.knob.setFixedSize(20, 20)
        self.knob.setStyleSheet("background:white;border-radius:10px;")
        row.addWidget(self.track)
        self.setChecked(False)

    def setChecked(self, checked: bool) -> None:
        self.checked = checked
        self.track.setStyleSheet(
            f"background:{BLUE if checked else '#CBD4DF'};border-radius:13px;"
        )
        self.knob.move(21 if checked else 3, 3)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.setChecked(not self.checked)
            self.toggled.emit(self.checked)
        super().mouseReleaseEvent(event)


def apply_fonts(app: QApplication) -> None:
    font = QFont("Microsoft YaHei UI", 9)
    font.setStyleStrategy(QFont.PreferAntialias)
    app.setFont(font)


STYLE = f"""
* {{ font-family: 'Microsoft YaHei UI', 'Segoe UI'; color: {INK}; }}
QMainWindow, QWidget#AppRoot {{ background: #EEF3F9; }}
QWidget {{ outline: none; }}
QLabel {{ background: transparent; }}
QLabel#Muted {{ color: {MUTED}; font-size: 12px; }}
QLabel#BodyStrong {{ font-size: 13px; font-weight: 600; }}
QLabel#CardTitle {{ font-size: 16px; font-weight: 650; }}
QLabel#PageTitle {{ font-size: 27px; font-weight: 700; letter-spacing: -.5px; }}
QLabel#Eyebrow {{ color: {BLUE}; font-size: 11px; font-weight: 700; letter-spacing: 1.4px; }}
QLabel#Pill {{ background: #E7F5F1; color: #168675; border-radius: 10px; padding: 4px 9px; font-size: 11px; font-weight: 600; }}
QWidget#Card {{ background: rgba(255,255,255,218); border: 1px solid rgba(255,255,255,245); border-radius: 18px; }}
QPushButton {{ background: #F0F4F8; border: 1px solid transparent; border-radius: 10px; padding: 9px 15px; font-size: 12px; font-weight: 600; }}
QPushButton:hover {{ background: #E6EEF8; }}
QPushButton:pressed {{ background: #D9E5F2; }}
QPushButton#Primary {{ background: {BLUE}; color: white; padding: 11px 22px; }}
QPushButton#Primary:hover {{ background: {BLUE_DARK}; }}
QPushButton:disabled {{ color: #9AA7B6; background: #EDF1F5; }}
QComboBox {{ background: #F3F6FA; border: 1px solid {BORDER}; border-radius: 9px; padding: 8px 12px; min-height: 20px; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox QAbstractItemView {{ background: white; border: 1px solid {BORDER}; selection-background-color: #E9F2FF; selection-color: {INK}; padding: 5px; }}
QSlider::groove:horizontal {{ height: 5px; background: #DFE7F0; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {BLUE}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: white; border: 1px solid #D1DCE8; width: 18px; height: 18px; margin: -7px 0; border-radius: 9px; }}
QSlider::groove:vertical {{ width: 5px; background: #DFE7F0; border-radius: 3px; }}
QSlider::sub-page:vertical {{ background: {BLUE}; border-radius: 3px; }}
QSlider::handle:vertical {{ background: white; border: 1px solid #C7D5E6; width: 18px; height: 18px; margin: 0 -7px; border-radius: 9px; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 6px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #C6D2DF; border-radius: 3px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QLineEdit, QTextEdit {{ background: white; border: 1px solid {BORDER}; border-radius: 9px; padding: 8px; selection-background-color: #CFE3FF; }}
QToolTip {{ background: {INK}; color: white; border: none; padding: 5px; }}
"""

