"""Frameless host window, native Mica backdrop, real frosted glass, product stage.

Backdrop stack, bottom to top:
  1. Windows Mica (DWM) blurs whatever sits behind the window.
  2. AmbientCanvas paints a translucent veil plus slowly drifting colour blobs
     and a faint dot grid, so the window never looks like a flat panel.
  3. GlassSurface crops the live background from a low-resolution snapshot
     (which is effectively a blur), then lays tint, sheen and a specular rim on
     top.  The crop-then-blur step is what makes a card read as glass instead
     of a translucent rectangle.
  4. HeadphoneStage animates the product: fade, slow rise from below, a gentle
     rotation that settles, a focus pull from soft to sharp, a light sweep and
     finally an idle float/sway.
"""

from __future__ import annotations

import ctypes
import math
import time

from PySide6.QtCore import (
    Property, QEasingCurve, QParallelAnimationGroup, QPauseAnimation, QPointF,
    QPropertyAnimation, QSequentialAnimationGroup,
    QRectF, Qt, QTimer, Signal,
)
from PySide6.QtGui import (
    QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .theme import THEME

_DWMWA_SYSTEMBACKDROP_TYPE = 38
_DWMWA_WINDOW_CORNER_PREFERENCE = 33
_BACKDROP_MICA = 2
_BACKDROP_ACRYLIC = 3
_CORNER_ROUND = 2

_SNAPSHOT_SCALE = 0.16


class _Margins(ctypes.Structure):
    _fields_ = [("left", ctypes.c_int), ("right", ctypes.c_int),
                ("top", ctypes.c_int), ("bottom", ctypes.c_int)]


def apply_window_backdrop(widget: QWidget, acrylic: bool = False) -> str:
    """Turn on the DWM system backdrop; returns a human-readable result."""
    try:
        hwnd = int(widget.winId())
        dwm = ctypes.windll.dwmapi
        margins = _Margins(1, 1, 1, 1)
        dwm.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))
        corner = ctypes.c_int(_CORNER_ROUND)
        dwm.DwmSetWindowAttribute(hwnd, _DWMWA_WINDOW_CORNER_PREFERENCE,
                                  ctypes.byref(corner), ctypes.sizeof(corner))
        kind = ctypes.c_int(_BACKDROP_ACRYLIC if acrylic else _BACKDROP_MICA)
        hr = dwm.DwmSetWindowAttribute(hwnd, _DWMWA_SYSTEMBACKDROP_TYPE,
                                       ctypes.byref(kind), ctypes.sizeof(kind))
        if hr == 0:
            return "系统 Mica 背景已启用" if not acrylic else "系统 Acrylic 背景已启用"
        return f"Mica 不可用（HRESULT 0x{hr & 0xFFFFFFFF:08X}），使用内置柔光背景"
    except Exception:
        return "Mica 不可用，使用内置柔光背景"


def _paint_veil(p: QPainter, rect: QRectF, opacity: float = 1.0, dots: bool = True) -> None:
    """Draw the ambient background.  Shared by the canvas and by card blurs."""
    t = THEME.theme
    p.save()
    p.setOpacity(opacity)
    p.fillRect(rect, QColor(t.bg))
    w, h = rect.width(), rect.height()
    now = time.time()
    for i, (r, g, b, a) in enumerate(t.blobs):
        angle = now * (0.045 + i * 0.016) + i * 1.9
        cx = w * (0.5 + 0.38 * math.cos(angle + i)) + rect.left()
        cy = h * (0.5 + 0.32 * math.sin(angle * 1.15 + i * 0.7)) + rect.top()
        radius = max(w, h) * (0.32 + 0.04 * i)
        grad = QRadialGradient(QPointF(cx, cy), radius)
        grad.setColorAt(0, QColor(r, g, b, a))
        grad.setColorAt(1, QColor(r, g, b, 0))
        p.fillRect(rect, grad)
    if t.name == "dark":
        streak = QLinearGradient(rect.topLeft(), rect.bottomRight())
        streak.setColorAt(0, QColor(*t.streak))
        streak.setColorAt(0.5, QColor(255, 255, 255, 0))
        streak.setColorAt(1, QColor(*t.streak))
        p.fillRect(rect, streak)
    if dots:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(*t.dot))
        step = 26
        for y in range(int(rect.top()) + 14, int(rect.bottom()), step):
            for x in range(int(rect.left()) + 14, int(rect.right()), step):
                p.drawEllipse(QPointF(x, y), 1.05, 1.05)
    p.restore()


class AmbientCanvas(QWidget):
    """Translucent veil over the DWM backdrop, animated with a slow timer."""

    def __init__(self) -> None:
        super().__init__()
        self._running = False
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self.update)

    def start(self) -> None:
        if not self._running:
            self._running = True
            self._timer.start()

    def stop(self) -> None:
        self._running = False
        self._timer.stop()

    def snapshot(self) -> QImage:
        """Render the ambient field at a low resolution: a cheap, even blur."""
        size = self.size()
        image = QImage(max(1, int(size.width() * _SNAPSHOT_SCALE)),
                       max(1, int(size.height() * _SNAPSHOT_SCALE)),
                       QImage.Format_ARGB32_Premultiplied)
        image.fill(Qt.transparent)
        p = QPainter(image)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(_SNAPSHOT_SCALE, _SNAPSHOT_SCALE)
        _paint_veil(p, QRectF(0, 0, size.width(), size.height()), dots=False)
        p.end()
        return image

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = THEME.theme
        _paint_veil(p, QRectF(self.rect()), opacity=t.bg_alpha / 255)


class BackdropSource:
    """One shared snapshot so every card blurs the same pixels."""

    def __init__(self, canvas: AmbientCanvas) -> None:
        self._canvas = canvas
        self._image: QImage | None = None
        self._stamp = 0.0

    def image(self) -> QImage:
        now = time.monotonic()
        if self._image is None or now - self._stamp > 0.6:
            self._image = self._canvas.snapshot()
            self._stamp = now
        return self._image

    def invalidate(self) -> None:
        self._image = None
        self._stamp = 0.0


SOURCE: BackdropSource | None = None


def bind_backdrop(canvas: AmbientCanvas) -> BackdropSource:
    global SOURCE
    SOURCE = BackdropSource(canvas)
    return SOURCE


def refresh_backdrop() -> None:
    if SOURCE is not None:
        SOURCE.invalidate()


class GlassSurface(QWidget):
    """Frosted card: blurred live background + tint + specular rim + shadow."""

    def __init__(self, padding: int = 20, radius: int = 20, title: str = "", subtitle: str = ""):
        super().__init__()
        self.padding = padding
        self.radius = radius
        # Room for the soft shadow to fade out; without it the widget clip
        # turns the rounded shadow into a straight edge.
        self.shadow_extent = 14
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.layout = QVBoxLayout(self)
        pad = padding + self.shadow_extent
        self.layout.setContentsMargins(pad, pad, pad, pad)
        self.layout.setSpacing(12)
        self.header = None
        self.setProperty("glass", True)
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

    def paintEvent(self, event) -> None:
        t = THEME.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        full = QRectF(self.rect())
        inset = self.shadow_extent
        r = full.adjusted(inset + 1.2, inset + 1.2, -(inset + 1.2), -(inset + 1.2))
        path = QPainterPath()
        path.addRoundedRect(r, self.radius, self.radius)

        # 1. soft drop shadow: a stack of fading rounded rects (no blur API in
        #    this Qt build), kept fully inside the widget so nothing is clipped.
        p.setPen(Qt.NoPen)
        spread = self.shadow_extent - 3
        steps = 9
        for i in range(steps):
            grow = spread * i / (steps - 1)
            alpha = t.shadow[3] * (1.0 - i / steps) ** 1.6 / steps * 2.4
            ring = QPainterPath()
            ring.addRoundedRect(
                r.adjusted(-grow * 0.55, -grow * 0.4 + 3, grow * 0.55, grow * 0.6 + 3),
                self.radius + grow * 0.5, self.radius + grow * 0.5)
            p.setBrush(QColor(t.shadow[0], t.shadow[1], t.shadow[2], int(alpha)))
            p.drawPath(ring)

        # 2. blurred slice of the live background
        drawn = False
        if SOURCE is not None and self.isVisible():
            window = self.window()
            if window is not None and window.width() > 1:
                origin = self.mapTo(window, QPointF(0, 0))
                source = SOURCE.image()
                scale = source.width() / float(window.width())
                sx = int(origin.x() * scale)
                sy = int(origin.y() * scale)
                sw = max(1, int(self.width() * scale))
                sh = max(1, int(self.height() * scale))
                slice_ = source.copy(sx, sy, min(sw, max(1, source.width() - sx)),
                                     min(sh, max(1, source.height() - sy)))
                if not slice_.isNull() and slice_.width() > 0 and slice_.height() > 0:
                    p.save()
                    p.setClipPath(path)
                    p.drawImage(r, slice_)
                    p.restore()
                    drawn = True
        if not drawn:
            p.fillPath(path, QColor(t.bg))

        # 3. tint + sheen
        p.fillPath(path, QColor(*t.glass))
        p.save()
        p.setClipPath(path)
        sheen = QLinearGradient(r.topLeft(), r.bottomLeft())
        sheen.setColorAt(0, QColor(*t.sheen))
        sheen.setColorAt(0.42, QColor(t.sheen[0], t.sheen[1], t.sheen[2], 8))
        sheen.setColorAt(1, QColor(t.sheen[0], t.sheen[1], t.sheen[2], 0))
        p.fillRect(r, sheen)
        p.restore()

        # 4. rim: bright upper lip, cooler lower edge
        rim = QLinearGradient(r.topLeft(), r.bottomRight())
        rim.setColorAt(0, QColor(*t.rim_top))
        rim.setColorAt(0.45, QColor(t.rim_top[0], t.rim_top[1], t.rim_top[2], t.rim_top[3] // 4))
        rim.setColorAt(1, QColor(*t.rim_bottom))
        p.setPen(QPen(rim, 1.15))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)


class HeadphoneStage(QWidget):
    """Product stage: floor shadow, glow, and a soft multi-phase entrance.

    Entrance: fade in while rising slowly from below, a slight rotation that
    settles, a focus pull from blurred to sharp, then a light sweep across the
    product.  After that the stage idles with a slow float and sway, so the
    product never freezes into a static sticker.
    """

    def __init__(self) -> None:
        super().__init__()
        self._pixmap: QPixmap | None = None
        self._fallback = True
        self._opacity = 0.0
        self._offset = 1.0
        self._tilt = 0.0
        self._scale = 0.9
        self._drift = 0.0
        self._focus = 1.0
        self._sweep = 1.0
        self._glow = 0.0
        self._float = 0.0
        self._sway = 0.0
        self._float_timer: QTimer | None = None
        self._float_clock = 0.0
        self._group: QParallelAnimationGroup | None = None
        self._soft_cache: tuple[float, QPixmap] | None = None
        self.setMinimumHeight(320)

    # --- animatable properties ---------------------------------------------
    def _get(self, name):
        return getattr(self, "_" + name)

    def _set(self, name, value):
        setattr(self, "_" + name, value)
        self.update()

    opacity = Property(float, lambda s: s._get("opacity"), lambda s, v: s._set("opacity", v))
    offset = Property(float, lambda s: s._get("offset"), lambda s, v: s._set("offset", v))
    tilt = Property(float, lambda s: s._get("tilt"), lambda s, v: s._set("tilt", v))
    stage_scale = Property(float, lambda s: s._get("scale"), lambda s, v: s._set("scale", v))
    drift = Property(float, lambda s: s._get("drift"), lambda s, v: s._set("drift", v))
    # NB: do not name this ``focus`` — QWidget already exposes a read-only
    # bool property called ``focus``, which shadows ours and silently kills
    # the focus-pull animation (the product then stays blurred forever).
    sharpness = Property(float, lambda s: s._get("focus"), lambda s, v: s._set("focus", v))
    sweep = Property(float, lambda s: s._get("sweep"), lambda s, v: s._set("sweep", v))
    glow = Property(float, lambda s: s._get("glow"), lambda s, v: s._set("glow", v))

    # --- entrance ----------------------------------------------------------
    def reset(self) -> None:
        """Hide the product (used while disconnected)."""
        self._stop_all()
        self._soft_cache = None
        for name, value in (("opacity", 0.0), ("offset", 1.0), ("tilt", 0.0),
                            ("scale", 0.88), ("drift", 0.0), ("focus", 0.0),
                            ("sweep", 1.0), ("glow", 0.0)):
            setattr(self, "_" + name, value)
        self.update()

    def _stop_all(self) -> None:
        if self._group is not None:
            self._group.stop()
            self._group = None
        if self._float_timer is not None:
            self._float_timer.stop()

    def reveal(self) -> None:
        """Soft entrance after the headset connects."""
        self._stop_all()
        self._soft_cache = None
        self._set("opacity", 0.0)
        self._set("offset", 1.0)
        self._set("tilt", -9.0)
        self._set("scale", 0.88)
        self._set("drift", 1.0)
        self._set("focus", 0.0)
        self._set("sweep", 0.0)
        self._set("glow", 0.0)

        group = QParallelAnimationGroup(self)

        def anim(prop: str, start: float, end: float, duration: int, curve, delay: int = 0):
            a = QPropertyAnimation(self, prop if isinstance(prop, bytes) else prop.encode(), self)
            a.setDuration(duration)
            a.setStartValue(start)
            a.setEndValue(end)
            a.setEasingCurve(curve)
            if delay:
                # QPropertyAnimation has no delay; chain a pause in front of it.
                chain = QSequentialAnimationGroup(self)
                chain.addAnimation(QPauseAnimation(delay, self))
                chain.addAnimation(a)
                group.addAnimation(chain)
            else:
                group.addAnimation(a)
            return a

        anim(b"opacity", 0.0, 1.0, 1100, QEasingCurve.InOutQuad, 60)
        anim(b"offset", 1.0, 0.0, 2100, QEasingCurve.InOutCubic, 60)
        anim(b"stage_scale", 0.88, 1.0, 2100, QEasingCurve.OutCubic, 60)
        anim(b"drift", 1.0, 0.0, 2300, QEasingCurve.InOutSine, 60)
        anim(b"sharpness", 0.0, 1.0, 1700, QEasingCurve.InOutCubic, 120)
        anim(b"glow", 0.0, 1.0, 2400, QEasingCurve.OutQuad, 200)
        anim(b"sweep", 0.0, 1.0, 1300, QEasingCurve.InOutSine, 1100)

        settle = QPropertyAnimation(self, b"tilt", self)
        settle.setDuration(2800)
        settle.setStartValue(-9.0)
        settle.setKeyValueAt(0.58, 2.2)
        settle.setEndValue(0.0)
        settle.setEasingCurve(QEasingCurve.InOutSine)
        group.addAnimation(settle)

        self._group = group
        group.start()
        QTimer.singleShot(2900, self._start_float)

    def _start_float(self) -> None:
        if self._float_timer is None:
            self._float_timer = QTimer(self)
            self._float_timer.setInterval(33)
            self._float_timer.timeout.connect(self._on_float)
        self._float_clock = 0.0
        self._float_timer.start()

    def _on_float(self) -> None:
        self._float_clock += 0.033
        self._float = math.sin(self._float_clock * 1.05)
        self._sway = math.sin(self._float_clock * 0.62 + 0.6)
        self.update()

    # --- artwork -----------------------------------------------------------
    def set_image(self, path: str) -> None:
        pix = QPixmap(path)
        if pix.isNull():
            self._fallback = True
            self.update()
            return
        image = pix.toImage()
        left, top, right, bottom = image.width(), image.height(), 0, 0
        for y in range(0, image.height(), 2):
            for x in range(0, image.width(), 2):
                if (image.pixel(x, y) >> 24) > 10:
                    left, right = min(left, x), max(right, x)
                    top, bottom = min(top, y), max(bottom, y)
        if right > left and bottom > top:
            pix = pix.copy(max(0, left - 4), max(0, top - 4),
                           min(image.width(), right - left + 9),
                           min(image.height(), bottom - top + 9))
        self._pixmap = pix
        self._soft_cache = None
        self._fallback = False
        self.update()

    def _soft(self, size, focus: float) -> QPixmap:
        """A deliberately small copy; stretching it back up reads as blur."""
        key = round(focus, 2)
        if self._soft_cache is not None and self._soft_cache[0] == key:
            return self._soft_cache[1]
        k = 0.07 + 0.93 * focus
        soft = self._pixmap.scaled(max(6, int(size.width() * k)), max(6, int(size.height() * k)),
                                   Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self._soft_cache = (key, soft)
        return soft

    # --- painting ----------------------------------------------------------
    def paintEvent(self, event) -> None:
        t = THEME.theme
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect())
        visible = self._opacity

        if visible > 0.01:
            glow = QRadialGradient(QPointF(r.center().x(), r.height() * 0.45), r.height() * 0.66)
            alpha = int(t.spotlight[3] * visible * (0.5 + 0.5 * self._glow))
            glow.setColorAt(0, QColor(*t.spotlight[:3], alpha))
            glow.setColorAt(0.68, QColor(*t.spotlight[:3], 0))
            p.fillRect(r, glow)

        floor_y = r.height() * 0.9
        bob = self._float * 5.0
        if visible > 0.01:
            spread = 0.5 - 0.1 * self._offset
            shadow = QRectF(r.center().x() - r.width() * spread * 0.62,
                            floor_y - 10, r.width() * spread * 1.24, 22)
            grad = QRadialGradient(shadow.center(), shadow.width() * 0.5)
            grad.setColorAt(0, QColor(*t.floor[:3], int(t.floor[3] * visible * (0.35 + 0.65 * self._glow))))
            grad.setColorAt(1, QColor(*t.floor[:3], 0))
            p.setPen(Qt.NoPen)
            p.setBrush(grad)
            p.drawEllipse(shadow)

        if visible <= 0.01:
            # Disconnected: keep a faint line-art placeholder so the hero
            # never collapses into an empty panel.
            p.save()
            p.setOpacity(0.06)
            p.translate(r.center().x(), floor_y - r.height() * 0.36)
            self._draw_headphones(p, min(r.width(), r.height()) * 0.58)
            p.restore()
            return

        p.save()
        p.setOpacity(visible)
        p.translate(r.center().x() - self._drift * 22, floor_y + self._offset * 118 - 6)
        p.rotate(self._tilt + self._sway * 1.3)
        p.scale(self._scale, self._scale)
        if self._pixmap is not None and not self._fallback:
            target = self._pixmap.size().scaled(int(r.width() * 0.84), int(r.height() * 0.8),
                                                Qt.KeepAspectRatio)
            box = QRectF(-target.width() / 2, -target.height() / 2 - bob,
                         target.width(), target.height())
            p.translate(0, -target.height() / 2)
            if self._focus >= 0.995:
                p.drawPixmap(box.toRect(), self._pixmap)
            else:
                p.drawPixmap(box.toRect(), self._soft(target, self._focus))
            if 0.0 < self._sweep < 1.0:
                # This PySide6 build exposes no saveLayer(), so composite the
                # light band on a transparent layer and mask it with the art.
                x = box.left() - box.width() * 0.4 + box.width() * 1.8 * self._sweep
                band = QLinearGradient(QPointF(x - box.width() * 0.22, box.top()),
                                       QPointF(x + box.width() * 0.22, box.top()))
                band.setColorAt(0, QColor(255, 255, 255, 0))
                band.setColorAt(0.5, QColor(255, 255, 255, 120))
                band.setColorAt(1, QColor(255, 255, 255, 0))
                layer = QPixmap(int(box.width()), int(box.height()))
                layer.fill(Qt.transparent)
                lp = QPainter(layer)
                lp.fillRect(QRectF(layer.rect()), band)
                lp.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                source = self._pixmap if self._focus >= 0.995 else self._soft(target, self._focus)
                lp.drawPixmap(layer.rect(), source)
                lp.end()
                p.drawPixmap(box.toRect(), layer)
        else:
            p.translate(0, -r.height() * 0.36 - bob)
            self._draw_headphones(p, min(r.width(), r.height()) * 0.62)
        p.restore()

    @staticmethod
    def _draw_headphones(p: QPainter, size: float) -> None:
        p.save()
        k = size / 300.0
        p.scale(k, k)
        grad = QLinearGradient(-130, -130, 100, 130)
        grad.setColorAt(0, QColor("#65758A"))
        grad.setColorAt(0.48, QColor("#24313F"))
        grad.setColorAt(1, QColor("#101823"))
        p.setBrush(Qt.NoBrush)
        pen = QPen(QColor("#27343F"), 26, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        arc = QPainterPath(QPointF(-116, 45))
        arc.cubicTo(QPointF(-148, -120), QPointF(148, -120), QPointF(116, 45))
        p.drawPath(arc)
        p.setPen(Qt.NoPen)
        for side in (-1, 1):
            p.save()
            p.translate(side * 110, 40)
            p.rotate(side * -9)
            p.setBrush(grad)
            p.drawRoundedRect(QRectF(-35, -58, 70, 135), 31, 31)
            p.setBrush(QColor("#0B121B"))
            p.drawRoundedRect(QRectF(-23, -45, 46, 110), 23, 23)
            p.restore()
        p.restore()


class HeadphoneArt(HeadphoneStage):
    """Backwards-compatible alias for the v3 widget name."""


class WindowChrome(QWidget):
    """Self-drawn title bar: drag to move, double-click to zoom, caption buttons."""

    minimize = Signal()
    maximize = Signal()
    close = Signal()
    theme = Signal()

    def __init__(self, title: str = "Sound Connect"):
        super().__init__()
        self.setFixedHeight(46)
        self.title = QLabel(title)
        self.title.setObjectName("Muted")
        row = QHBoxLayout(self)
        row.setContentsMargins(18, 0, 10, 0)
        row.setSpacing(2)
        row.addWidget(self.title)
        row.addStretch()
        self.buttons: list[QPushButton] = []
        for name, signal in (("theme", self.theme), ("minimize", self.minimize),
                             ("maximize", self.maximize), ("close", self.close)):
            b = QPushButton(self)
            b.setFixedSize(40, 30)
            b.setCursor(Qt.ArrowCursor)
            b.setProperty("chrome", name)
            b.setAttribute(Qt.WA_TranslucentBackground, True)
            b.setStyleSheet("background: transparent; border: none;")
            b.clicked.connect(signal)
            row.addWidget(b)
            self.buttons.append(b)

    def button_at(self, pos) -> QPushButton | None:
        for b in self.buttons:
            if b.geometry().contains(pos):
                return b
        return None

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = THEME.theme
        for b in self.buttons:
            r = QRectF(b.geometry())
            kind = b.property("chrome")
            p.setPen(Qt.NoPen)
            if b.underMouse():
                p.setBrush(QColor(232, 74, 74, 210) if kind == "close" else QColor(*t.accent_soft))
                p.drawRoundedRect(r, 8, 8)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(t.ink), 1.3, Qt.SolidLine, Qt.RoundCap))
            c = r.center()
            if kind == "minimize":
                p.drawLine(QPointF(c.x() - 6, c.y()), QPointF(c.x() + 6, c.y()))
            elif kind == "maximize":
                p.drawRoundedRect(QRectF(c.x() - 5.5, c.y() - 5, 11, 10), 2, 2)
            elif kind == "close":
                p.drawLine(QPointF(c.x() - 5, c.y() - 5), QPointF(c.x() + 5, c.y() + 5))
                p.drawLine(QPointF(c.x() - 5, c.y() + 5), QPointF(c.x() + 5, c.y() - 5))
            else:
                self._paint_theme_icon(p, c, t)

    @staticmethod
    def _paint_theme_icon(p: QPainter, c: QPointF, t) -> None:
        mode = THEME.mode
        if mode == "dark":
            moon = QPainterPath()
            moon.addEllipse(QPointF(c.x(), c.y()), 6.2, 6.2)
            cut = QPainterPath()
            cut.addEllipse(QPointF(c.x() + 3.4, c.y() - 2.2), 5.6, 5.6)
            p.setBrush(QColor(t.ink))
            p.setPen(Qt.NoPen)
            p.drawPath(moon.subtracted(cut))
            return
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(t.ink), 1.3, Qt.SolidLine, Qt.RoundCap))
        if mode == "light":
            p.drawEllipse(QPointF(c.x(), c.y()), 3.4, 3.4)
            for i in range(8):
                a = math.radians(i * 45)
                p.drawLine(QPointF(c.x() + 5.6 * math.cos(a), c.y() + 5.6 * math.sin(a)),
                           QPointF(c.x() + 7.4 * math.cos(a), c.y() + 7.4 * math.sin(a)))
        else:  # system: half-filled disc
            p.drawEllipse(QPointF(c.x(), c.y()), 6.0, 6.0)
            half = QPainterPath()
            half.moveTo(c.x(), c.y() - 6.0)
            half.arcTo(QRectF(c.x() - 6.0, c.y() - 6.0, 12.0, 12.0), 90, -180)
            half.closeSubpath()
            p.fillPath(half, QColor(t.ink))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self.button_at(event.position().toPoint()) is None:
            window = self.window()
            if window is not None and not window.isMaximized():
                window.startSystemMove()
                return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.maximize.emit()
        super().mouseDoubleClickEvent(event)
