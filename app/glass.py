"""Liquid glass controls, painted with specular edges and a soft refraction tint."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget


class GlassTile(QPushButton):
    """A glass capsule with a moving reflection that follows the pointer."""

    def __init__(self, title: str, subtitle: str, icon, selected: bool = False):
        super().__init__()
        self.title, self.subtitle = title, subtitle
        self._icon = icon
        self.selected = selected
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(112)
        self.setMouseTracking(True)
        self._glow = 0.0
        self._pointer = QPointF(.25, .1)
        self._hover_animation = QPropertyAnimation(self, b"glow", self)
        self._hover_animation.setDuration(350)
        self._hover_animation.setEasingCurve(QEasingCurve.OutCubic)

    def get_glow(self):
        return self._glow

    def set_glow(self, value):
        self._glow = value
        self.update()

    glow = __import__('PySide6.QtCore', fromlist=['Property']).Property(float, get_glow, set_glow)

    def set_selected(self, selected):
        self.selected = selected
        self.update()

    def enterEvent(self, event):
        self._animate(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._animate(0.0)
        super().leaveEvent(event)

    def mouseMoveEvent(self, event):
        if self.width() and self.height():
            self._pointer = QPointF(event.position().x() / self.width(), event.position().y() / self.height())
            self.update()
        super().mouseMoveEvent(event)

    def _animate(self, end):
        self._hover_animation.stop()
        self._hover_animation.setStartValue(self._glow)
        self._hover_animation.setEndValue(end)
        self._hover_animation.start()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        radius = 19
        path = QPainterPath()
        path.addRoundedRect(r, radius, radius)
        tint = QColor(226, 240, 255, 218) if self.selected else QColor(255, 255, 255, 112)
        if self.isDown():
            tint.setAlpha(max(100, tint.alpha() - 20))
        p.fillPath(path, tint)
        # Bright upper lip, cool lower rim: the thickness of a glass surface.
        edge = QLinearGradient(r.topLeft(), r.bottomRight())
        edge.setColorAt(0, QColor(255, 255, 255, 245))
        edge.setColorAt(.46, QColor(255, 255, 255, 70))
        edge.setColorAt(1, QColor(112, 158, 201, 120))
        p.setPen(QPen(edge, 1.25))
        p.drawPath(path)
        p.save()
        p.setClipPath(path)
        top = QLinearGradient(r.topLeft(), r.bottomLeft())
        top.setColorAt(0, QColor(255, 255, 255, 150 + int(self._glow * 60)))
        top.setColorAt(.36, QColor(255, 255, 255, 16))
        top.setColorAt(1, QColor(153, 190, 227, 18))
        p.fillRect(r, top)
        if self._glow:
            center = QPointF(r.left() + self._pointer.x() * r.width(), r.top() + self._pointer.y() * r.height())
            glow = QRadialGradient(center, r.width() * .6)
            glow.setColorAt(0, QColor(255, 255, 255, int(120 * self._glow)))
            glow.setColorAt(.5, QColor(172, 217, 255, int(38 * self._glow)))
            glow.setColorAt(1, QColor(255, 255, 255, 0))
            p.fillRect(r, glow)
        p.restore()
        if self.selected:
            p.setPen(QPen(QColor(89, 159, 244, 185), 1.4))
            p.drawPath(path)
        p.drawPixmap(15, 18, self._icon.pixmap(26, 26))
        p.setPen(QColor("#172E48" if self.selected else "#3B4B60"))
        font = self.font()
        font.setBold(True)
        font.setPointSize(10)
        p.setFont(font)
        p.drawText(r.adjusted(53, 17, -12, -49), Qt.AlignLeft | Qt.AlignVCenter, self.title)
        p.setPen(QColor("#7C8A9C"))
        font.setPointSize(8)
        font.setBold(False)
        p.setFont(font)
        p.drawText(r.adjusted(16, 56, -12, -11), Qt.AlignLeft | Qt.AlignBottom, self.subtitle)


class GlassSwitch(QWidget):
    """An iOS-like translucent switch with a sliding specular knob."""
    toggled = Signal(bool)

    def __init__(self, title: str, detail: str = ""):
        super().__init__()
        self.checked = False
        self._position = 0.0
        self.setCursor(Qt.PointingHandCursor)
        row = QVBoxLayout(self)
        row.setContentsMargins(0, 3, 0, 3)
        from PySide6.QtWidgets import QHBoxLayout, QLabel
        line = QHBoxLayout()
        text = QVBoxLayout()
        heading = QLabel(title)
        heading.setObjectName("BodyStrong")
        text.addWidget(heading)
        if detail:
            desc = QLabel(detail)
            desc.setObjectName("Muted")
            desc.setWordWrap(True)
            text.addWidget(desc)
        line.addLayout(text, 1)
        self.track = _SwitchTrack(self)
        self.track.clicked.connect(self._toggle)
        line.addWidget(self.track)
        row.addLayout(line)

    def setChecked(self, checked):
        self.checked = bool(checked)
        self.track.set_checked(self.checked)

    def _toggle(self):
        self.setChecked(not self.checked)
        self.toggled.emit(self.checked)


class LiquidActionButton(QPushButton):
    """Primary action with a blue glass lens and luminous upper rim."""

    def __init__(self, text: str):
        super().__init__(text)
        self.setMinimumHeight(44)
        self.setCursor(Qt.PointingHandCursor)
        self._hover = False

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(r, 12, 12)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor(100, 190, 255, 245) if self._hover else QColor(75, 171, 255, 240))
        g.setColorAt(.5, QColor(25, 130, 252, 242))
        g.setColorAt(1, QColor(11, 98, 222, 245))
        p.fillPath(path, g)
        p.save()
        p.setClipPath(path)
        highlight = QLinearGradient(r.topLeft(), r.bottomLeft())
        highlight.setColorAt(0, QColor(255, 255, 255, 180))
        highlight.setColorAt(.52, QColor(255, 255, 255, 18))
        highlight.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillRect(r, highlight)
        p.restore()
        p.setPen(QPen(QColor(230, 247, 255, 210), 1))
        p.drawPath(path)
        p.setPen(QColor("white"))
        font = self.font()
        font.setBold(True)
        p.setFont(font)
        p.drawText(r, Qt.AlignCenter, self.text())

    def setChecked(self, checked):
        self.checked = bool(checked)
        self.track.set_checked(self.checked)

    def _toggle(self):
        self.setChecked(not self.checked)
        self.toggled.emit(self.checked)


class _SwitchTrack(QWidget):
    clicked = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.checked = False
        self._position = 0.0
        self.setFixedSize(50, 30)
        self._animation = QPropertyAnimation(self, b"position", self)
        self._animation.setDuration(260)
        self._animation.setEasingCurve(QEasingCurve.OutBack)

    def get_position(self):
        return self._position

    def set_position(self, value):
        self._position = value
        self.update()

    position = __import__('PySide6.QtCore', fromlist=['Property']).Property(float, get_position, set_position)

    def set_checked(self, checked):
        self.checked = checked
        self._animation.stop()
        self._animation.setStartValue(self._position)
        self._animation.setEndValue(float(checked))
        self._animation.start()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 2, -1, -2)
        bg = QLinearGradient(r.topLeft(), r.bottomRight())
        bg.setColorAt(0, QColor(104, 185, 255, 245) if self.checked else QColor(197, 209, 222, 230))
        bg.setColorAt(1, QColor(19, 119, 247, 245) if self.checked else QColor(214, 222, 233, 220))
        p.setBrush(bg)
        p.setPen(QPen(QColor(255, 255, 255, 200), .8))
        p.drawRoundedRect(r, r.height()/2, r.height()/2)
        x = r.left() + 2 + self._position * (r.width() - r.height())
        knob = QRectF(x, r.top()+2, r.height()-4, r.height()-4)
        p.setBrush(QColor(255, 255, 255, 250))
        p.setPen(QPen(QColor(255, 255, 255), .7))
        p.drawEllipse(knob)
        p.setPen(QPen(QColor(160, 190, 215, 100), .6))
        p.drawArc(knob, 200*16, 140*16)
