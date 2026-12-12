"""Custom lightweight controls for the desktop UI.

Every colour is read from ``THEME.theme`` at paint time, so light/dark
switching never needs a rebuild.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

from .design import svg_icon
from .glass import GlassTile
from .theme import THEME


class BatteryGauge(QWidget):
    """Ring gauge with a short battery body in the middle."""

    def __init__(self, compact: bool = False):
        super().__init__()
        self.level = None
        self.charging = False
        self.compact = compact
        size = 96 if compact else 128
        self.setFixedSize(size, size)

    def set_state(self, level, charging=False):
        self.level = level
        self.charging = charging
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = THEME.theme
        r = self.rect().adjusted(8, 8, -8, -8)
        width = 6 if self.compact else 8
        p.setPen(QPen(QColor(t.groove), width, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(r, 0, 360 * 16)
        if self.level is not None:
            colour = QColor("#24B697") if self.charging else QColor(t.blue)
            p.setPen(QPen(colour, width, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(r, 90 * 16, -int(360 * 16 * max(0, min(100, self.level)) / 100))
        p.setPen(QColor(t.ink))
        f = QFont("Segoe UI Variable Display", 15 if self.compact else 20)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.drawText(r, Qt.AlignCenter, "--" if self.level is None else f"{self.level}%")


class ModeTile(QPushButton):
    """Legacy solid mode tile, kept for compatibility."""

    def __init__(self, icon: str, title: str, subtitle: str):
        super().__init__()
        self.title, self.subtitle = title, subtitle
        self.icon_name = icon
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(104)
        self._update_style()

    def _update_style(self):
        t = THEME.theme
        self.setStyleSheet(f"""
            QPushButton {{ background: {t.control_hover if self.isChecked() else t.control};
                border: 1px solid {t.blue if self.isChecked() else t.control_border};
                border-radius: 14px; text-align: left; padding: 14px; }}
        """)
        self.setIcon(svg_icon(self.icon_name, t.blue if self.isChecked() else t.muted, 27))
        self.setText(f"   {self.title}\n   {self.subtitle}")

    def setChecked(self, checked):
        super().setChecked(checked)
        self._update_style()


class LiquidModeTile(QWidget):
    clicked = Signal()

    def __init__(self, icon: str, title: str, subtitle: str):
        super().__init__()
        self.icon_name = icon
        self.button = GlassTile(title, subtitle, svg_icon(icon, THEME.theme.muted, 27))
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.button)
        self.button.clicked.connect(self.clicked)

    def setChecked(self, checked):
        self.button.set_selected(checked)
        t = THEME.theme
        self.button.set_icon(svg_icon(self.icon_name, t.blue if checked else t.muted, 27))

    def restyle(self):
        self.setChecked(self.button.selected)


class Equalizer(QWidget):
    """A ten-band vertical EQ with direct dragging and per-band readouts."""

    bandsChanged = Signal(int, int)
    editingFinished = Signal()

    def __init__(self, frequencies, maximum=12, offset=6):
        super().__init__()
        self.offset = offset
        self.frequencies = frequencies
        self.sliders = []
        self.values = []
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 6, 0, 0)
        row.setSpacing(8)
        for i, frequency in enumerate(frequencies):
            col = QVBoxLayout()
            col.setSpacing(8)
            value = QLabel("0")
            value.setAlignment(Qt.AlignCenter)
            value.setObjectName("BodyStrong")
            slider = QSlider(Qt.Vertical)
            slider.setRange(0, maximum)
            slider.setValue(offset)
            slider.setMinimumHeight(180)
            slider.valueChanged.connect(lambda v, i=i: self._changed(i, v))
            slider.sliderReleased.connect(self.editingFinished)
            name = QLabel(frequency)
            name.setObjectName("Muted")
            name.setAlignment(Qt.AlignCenter)
            col.addWidget(value)
            col.addWidget(slider, 1, Qt.AlignHCenter)
            col.addWidget(name)
            row.addLayout(col, 1)
            self.sliders.append(slider)
            self.values.append(value)

    def _changed(self, index, value):
        self.values[index].setText(f"{value - self.offset:+d}")
        self.bandsChanged.emit(index, value)

    def set_values(self, bands):
        for slider, label, value in zip(self.sliders, self.values, bands):
            slider.blockSignals(True)
            slider.setValue(value)
            slider.blockSignals(False)
            label.setText(f"{value - self.offset:+d}")

    def get_values(self):
        return [s.value() for s in self.sliders]


class SettingRow(QWidget):
    def __init__(self, title: str, detail: str, control: QWidget):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 5, 0, 5)
        text = QVBoxLayout()
        text.setSpacing(4)
        label = QLabel(title)
        label.setObjectName("BodyStrong")
        text.addWidget(label)
        if detail:
            sub = QLabel(detail)
            sub.setObjectName("Muted")
            sub.setWordWrap(True)
            text.addWidget(sub)
        row.addLayout(text, 1)
        row.addWidget(control)


class DeviceRow(QWidget):
    """One remembered device in the multipoint list."""

    def __init__(self, name: str, mac: str, codec: str):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 6, 0, 6)
        row.setSpacing(12)
        icon = QLabel()
        icon.setPixmap(svg_icon("phone", THEME.theme.muted, 18).pixmap(18, 18))
        row.addWidget(icon)
        text = QVBoxLayout()
        text.setSpacing(2)
        title = QLabel(name)
        title.setObjectName("BodyStrong")
        text.addWidget(title)
        sub = QLabel(mac)
        sub.setObjectName("Muted")
        text.addWidget(sub)
        row.addLayout(text, 1)
        badge = QLabel(codec)
        badge.setObjectName("Pill")
        row.addWidget(badge)


class KeyValue(QWidget):
    """Label above value, used by the device-info grid."""

    def __init__(self, title: str):
        super().__init__()
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(4)
        label = QLabel(title)
        label.setObjectName("Muted")
        col.addWidget(label)
        self.value = QLabel("—")
        self.value.setObjectName("BodyStrong")
        self.value.setWordWrap(True)
        col.addWidget(self.value)
