"""Liquid glass controls, painted with specular edges and a soft refraction tint.

Every colour comes from the live theme, so light/dark switches are free.
"""

from __future__ import annotations

from PySide6.QtCore import (
    QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, Signal,
)
from PySide6.QtGui import (
    QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient,
)
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .design import svg_icon
from .theme import THEME

_Property = __import__("PySide6.QtCore", fromlist=["Property"]).Property


def _rim(p: QPainter, path: QPainterPath, r: QRectF, width: float = 1.2) -> None:
    """Bright upper lip fading to a cooler lower edge: the thickness of glass."""
    t = THEME.theme
    edge = QLinearGradient(r.topLeft(), r.bottomRight())
    edge.setColorAt(0, QColor(*t.rim_top))
    edge.setColorAt(0.46, QColor(t.rim_top[0], t.rim_top[1], t.rim_top[2], t.rim_top[3] // 4))
    edge.setColorAt(1, QColor(*t.rim_bottom))
    p.setPen(QPen(edge, width))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)


def _sheen(p: QPainter, r: QRectF, strength: float) -> None:
    t = THEME.theme
    top = QLinearGradient(r.topLeft(), r.bottomLeft())
    top.setColorAt(0, QColor(t.sheen[0], t.sheen[1], t.sheen[2], int(t.sheen[3] * strength)))
    top.setColorAt(0.4, QColor(t.sheen[0], t.sheen[1], t.sheen[2], 12))
    top.setColorAt(1, QColor(t.sheen[0], t.sheen[1], t.sheen[2], 0))
    p.fillRect(r, top)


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

    def set_icon(self, icon):
        self._icon = icon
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
        t = THEME.theme
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        radius = 19
        path = QPainterPath()
        path.addRoundedRect(r, radius, radius)
        tint = QColor(*(t.glass_selected if self.selected else t.glass))
        if self.isDown():
            tint.setAlpha(max(12, tint.alpha() - 24))
        p.fillPath(path, tint)
        p.save()
        p.setClipPath(path)
        _sheen(p, r, 1.0 + self._glow * 0.6)
        if self._glow:
            center = QPointF(r.left() + self._pointer.x() * r.width(), r.top() + self._pointer.y() * r.height())
            glow = QRadialGradient(center, r.width() * .6)
            glow.setColorAt(0, QColor(255, 255, 255, int((70 if t.name == "dark" else 120) * self._glow)))
            glow.setColorAt(.5, QColor(172, 217, 255, int((26 if t.name == "dark" else 38) * self._glow)))
            glow.setColorAt(1, QColor(255, 255, 255, 0))
            p.fillRect(r, glow)
        p.restore()
        _rim(p, path, r, 1.25)
        if self.selected:
            p.setPen(QPen(QColor(t.blue), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
        p.drawPixmap(15, 18, self._icon.pixmap(26, 26))
        p.setPen(QColor(t.blue if self.selected else t.ink))
        font = self.font()
        font.setBold(True)
        font.setPointSize(10)
        p.setFont(font)
        p.drawText(r.adjusted(53, 17, -12, -49), Qt.AlignLeft | Qt.AlignVCenter, self.title)
        p.setPen(QColor(t.muted))
        font.setPointSize(8)
        font.setBold(False)
        p.setFont(font)
        p.drawText(r.adjusted(16, 56, -12, -11), Qt.AlignLeft | Qt.AlignBottom, self.subtitle)


class LiquidNavButton(QPushButton):
    """Sidebar row: near-clear glass with a refracting edge and a jelly press.

    Idle it is a highly transparent pane: almost no fill, only a bright upper
    lip, a soft light pool along the lower edge (the lens effect) and a hairline
    that separates it from the backdrop.  Hovering drags a highlight under the
    pointer; pressing squashes it and releasing lets it spring back with a
    little overshoot, like a wet gel cap.
    """

    RADIUS = 14

    def __init__(self, icon: str, label: str):
        super().__init__()
        self.icon_name = icon
        self.label = label
        self._glow = 0.0
        self._squash = 0.0
        self._pointer = QPointF(0.25, 0.2)
        self.setCheckable(True)
        # Opt out of the global QPushButton skin: it paints an opaque
        # radius-11 box that does not line up with our radius-14 pane and
        # shows up as square corners behind the rounded glass.
        self.setObjectName("LiquidNav")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(46)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._glow_anim = QPropertyAnimation(self, b"glow", self)
        self._squash_anim = QPropertyAnimation(self, b"squash", self)

    # --- animatable properties ---------------------------------------------
    def get_glow(self):
        return self._glow

    def set_glow(self, value):
        self._glow = value
        self.update()

    glow = _Property(float, get_glow, set_glow)

    def get_squash(self):
        return self._squash

    def set_squash(self, value):
        self._squash = value
        self.update()

    squash = _Property(float, get_squash, set_squash)

    def restyle(self):
        self.update()

    # --- interaction --------------------------------------------------------
    def _run(self, anim, end, duration, curve):
        anim.stop()
        anim.setStartValue(self._glow if anim is self._glow_anim else self._squash)
        anim.setEndValue(end)
        anim.setDuration(duration)
        anim.setEasingCurve(curve)
        anim.start()

    def enterEvent(self, event):
        self._run(self._glow_anim, 1.0, 320, QEasingCurve.OutCubic)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._run(self._glow_anim, 0.0, 420, QEasingCurve.OutCubic)
        super().leaveEvent(event)

    def mouseMoveEvent(self, event):
        if self.width() and self.height():
            self._pointer = QPointF(event.position().x() / self.width(),
                                    event.position().y() / self.height())
            self.update()
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event):
        self._run(self._squash_anim, 1.0, 110, QEasingCurve.OutCubic)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        # OutBack overshoots past 0: the pane stretches, then settles.
        self._run(self._squash_anim, 0.0, 460, QEasingCurve.OutBack)
        super().mouseReleaseEvent(event)

    # --- painting -----------------------------------------------------------
    def paintEvent(self, event) -> None:
        t = THEME.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        full = QRectF(self.rect())
        s = self._squash

        # Jelly: press squeezes it down and bulges it out; a negative value
        # (overshoot) stretches it the other way for a moment.
        p.translate(full.center())
        p.scale(1.0 + 0.035 * s, 1.0 - 0.075 * s)
        p.translate(-full.center())

        r = full.adjusted(2, 2, -2, -2)
        path = QPainterPath()
        path.addRoundedRect(r, self.RADIUS, self.RADIUS)
        checked = self.isChecked()
        dark = t.name == "dark"

        # 1. body: clear glass, only a whisper of fill
        body = QColor(*(t.glass_selected if checked else t.glass))
        if not checked:
            body.setAlpha(int(body.alpha() * 0.42))
        p.setPen(Qt.NoPen)
        p.fillPath(path, body)

        p.save()
        p.setClipPath(path)
        # 2. refraction: light pools along the lower edge, as in a thick lens
        caustic = QLinearGradient(r.topLeft(), r.bottomLeft())
        caustic.setColorAt(0.0, QColor(255, 255, 255, 0))
        caustic.setColorAt(0.5, QColor(255, 255, 255, 0))
        caustic.setColorAt(1.0, QColor(255, 255, 255, 46 if dark else 82))
        p.fillRect(r, caustic)
        # 3. upper sheen
        _sheen(p, r, 0.5 + 0.5 * self._glow)
        # 4. highlight that follows the pointer
        if self._glow > 0.01:
            center = QPointF(r.left() + self._pointer.x() * r.width(),
                              r.top() + self._pointer.y() * r.height())
            glow = QRadialGradient(center, r.width() * 0.55)
            glow.setColorAt(0, QColor(255, 255, 255, int((60 if dark else 112) * self._glow)))
            glow.setColorAt(0.5, QColor(172, 217, 255, int((22 if dark else 34) * self._glow)))
            glow.setColorAt(1, QColor(255, 255, 255, 0))
            p.fillRect(r, glow)
        # 5. pressed: the glass turns wetter and brighter
        if s > 0.01:
            p.fillPath(path, QColor(255, 255, 255, int(34 * s)))
        p.restore()

        # 6. refracting edge
        _rim(p, path, r, 1.35)
        if checked:
            p.setPen(QPen(QColor(t.blue), 1.4))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)

        color = t.blue if checked else t.muted
        p.drawPixmap(QPointF(r.left() + 14, r.center().y() - 10),
                     svg_icon(self.icon_name, color, 20).pixmap(20, 20))
        font = QFont(self.font())
        font.setPixelSize(13)
        font.setWeight(QFont.DemiBold if checked else QFont.Medium)
        p.setFont(font)
        p.setPen(QColor(color))
        p.drawText(r.adjusted(46, 0, -12, 0), Qt.AlignVCenter | Qt.AlignLeft, self.label)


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
        self._press = 0.0
        self._press_anim = QPropertyAnimation(self, b"press", self)
        self._press_anim.setDuration(190)
        self._press_anim.setEasingCurve(QEasingCurve.OutBack)

    def get_press(self):
        return self._press

    def set_press(self, value):
        self._press = value
        self.update()

    press = _Property(float, get_press, set_press)

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def _animate_press(self, end):
        self._press_anim.stop()
        self._press_anim.setStartValue(self._press)
        self._press_anim.setEndValue(end)
        self._press_anim.start()

    def mousePressEvent(self, event):
        self._animate_press(1.0)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self._animate_press(0.0)
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = THEME.theme
        k = 1.0 - 0.045 * self._press
        full = QRectF(self.rect())
        r = QRectF(full.center().x() - full.width() * k / 2,
                   full.center().y() - full.height() * k / 2,
                   full.width() * k, full.height() * k).adjusted(1, 1, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(r, 12, 12)
        base, deep = QColor(t.blue), QColor(t.blue_dark)
        light = QColor(108, 196, 255) if self._hover else QColor(78, 174, 255)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor(light.red(), light.green(), light.blue(), 250))
        g.setColorAt(.5, QColor(base.red(), base.green(), base.blue(), 246))
        g.setColorAt(1, QColor(deep.red(), deep.green(), deep.blue(), 248))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(*t.shadow))
        shadow = QPainterPath()
        shadow.addRoundedRect(r.translated(0, 3), 12, 12)
        p.drawPath(shadow)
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
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.setPen(QColor("white"))
        font = self.font()
        font.setBold(True)
        p.setFont(font)
        text_rect = r
        if self.icon().isNull() is False:
            pix = self.icon().pixmap(18, 18)
            text_width = p.fontMetrics().horizontalAdvance(self.text())
            total = 18 + 8 + text_width
            left = r.center().x() - total / 2
            p.drawPixmap(QPointF(left, r.center().y() - 9), pix)
            text_rect = QRectF(left + 26, r.top(), text_width + 4, r.height())
        p.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, self.text())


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
        t = THEME.theme
        r = QRectF(self.rect()).adjusted(1, 2, -1, -2)
        bg = QLinearGradient(r.topLeft(), r.bottomRight())
        if self.checked:
            bg.setColorAt(0, QColor(112, 190, 255, 250))
            bg.setColorAt(1, QColor(QColor(t.blue).red(), QColor(t.blue).green(), QColor(t.blue).blue(), 248))
        elif t.name == "dark":
            bg.setColorAt(0, QColor(255, 255, 255, 44))
            bg.setColorAt(1, QColor(255, 255, 255, 26))
        else:
            bg.setColorAt(0, QColor(197, 209, 222, 236))
            bg.setColorAt(1, QColor(214, 222, 233, 226))
        p.setBrush(bg)
        p.setPen(QPen(QColor(*t.rim_top), .9))
        p.drawRoundedRect(r, r.height()/2, r.height()/2)
        x = r.left() + 2 + self._position * (r.width() - r.height())
        knob = QRectF(x, r.top()+2, r.height()-4, r.height()-4)
        knob_shadow = QRectF(knob.translated(0, 1.5))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(*t.shadow))
        p.drawEllipse(knob_shadow)
        p.setBrush(QColor(255, 255, 255, 252) if t.name == "light" else QColor(236, 242, 250, 252))
        p.setPen(QPen(QColor(255, 255, 255, 190), .7))
        p.drawEllipse(knob)
        p.setPen(QPen(QColor(160, 190, 215, 120 if t.name == "light" else 60), .6))
        p.drawArc(knob, 200*16, 140*16)
