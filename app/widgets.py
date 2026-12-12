"""Custom lightweight controls for the desktop UI."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .design import BLUE, INK, MUTED, svg_icon
from .glass import GlassTile


class BatteryGauge(QWidget):
    def __init__(self, compact: bool = False):
        super().__init__()
        self.level = None
        self.charging = False
        self.compact = compact
        self.setFixedSize(94 if compact else 120, 94 if compact else 120)

    def set_state(self, level, charging=False):
        self.level = level
        self.charging = charging
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect().adjusted(9, 9, -9, -9)
        p.setPen(QPen(QColor("#E0E8F1"), 7, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(r, 0, 360 * 16)
        if self.level is not None:
            p.setPen(QPen(QColor("#24B697" if self.charging else BLUE), 7, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(r, 90 * 16, -int(360 * 16 * max(0, min(100, self.level)) / 100))
        p.setPen(QColor(INK))
        f = QFont("Segoe UI", 17 if self.compact else 22)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.drawText(r, Qt.AlignCenter, "--" if self.level is None else f"{self.level}%")


class ModeTile(QPushButton):
    def __init__(self, icon: str, title: str, subtitle: str):
        super().__init__()
        self.title, self.subtitle = title, subtitle
        self.icon_name = icon
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(104)
        self.setIconSize(__import__('PySide6.QtCore', fromlist=['QSize']).QSize(27, 27))
        font = self.font()
        font.setPointSize(10)
        self.setFont(font)
        self._update_style()

    def _update_style(self):
        self.setStyleSheet(f"""
            QPushButton {{ background: {'#EAF3FF' if self.isChecked() else '#F5F8FC'};
                border: 1px solid {'#9EC8FF' if self.isChecked() else '#EDF1F6'};
                border-radius: 14px; text-align:left; padding:14px; }}
            QPushButton:hover {{ background: {'#E3EFFF' if self.isChecked() else '#EDF3FA'}; }}
        """)
        self.setIcon(svg_icon(self.icon_name, BLUE if self.isChecked() else MUTED, 27))
        self.setText(f"   {self.title}\n   {self.subtitle}")

    def setChecked(self, checked):
        super().setChecked(checked)
        self._update_style()


class LiquidModeTile(QWidget):
    clicked = Signal()

    def __init__(self, icon: str, title: str, subtitle: str):
        super().__init__()
        self.button = GlassTile(title, subtitle, svg_icon(icon, "#59789B", 27))
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.button)
        self.button.clicked.connect(self.clicked)

    def setChecked(self, checked):
        self.button.set_selected(checked)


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
        from PySide6.QtWidgets import QSlider
        for i, frequency in enumerate(frequencies):
            col = QVBoxLayout()
            col.setSpacing(8)
            value = QLabel("0")
            value.setAlignment(Qt.AlignCenter)
            value.setStyleSheet("font-family:'Segoe UI';font-size:12px;font-weight:600;")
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

