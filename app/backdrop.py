"""Translucent desktop backdrop and lightweight liquid-glass painting."""

from __future__ import annotations

import ctypes
from ctypes import wintypes

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QRadialGradient
from PySide6.QtWidgets import QWidget


class ACCENT_POLICY(ctypes.Structure):
    _fields_ = [("AccentState", ctypes.c_int), ("AccentFlags", ctypes.c_int),
                ("GradientColor", ctypes.c_uint), ("AnimationId", ctypes.c_int)]


class WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
    _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.c_void_p),
                ("SizeOfData", ctypes.c_size_t)]


def enable_blur(widget: QWidget) -> bool:
    """Use the native Windows acrylic host backdrop, with a Qt fallback."""
    try:
        hwnd = int(widget.winId())
        dwm = ctypes.windll.dwmapi
        # Extend a glass frame into the whole client area.
        class MARGINS(ctypes.Structure):
            _fields_ = [(n, ctypes.c_int) for n in ("left", "right", "top", "bottom")]
        margins = MARGINS(-1, -1, -1, -1)
        dwm.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))
        accent = ACCENT_POLICY(4, 2, 0x30FFFFFF, 0)  # ACCENT_ENABLE_ACRYLICBLURBEHIND
        data = WINDOWCOMPOSITIONATTRIBDATA(19, ctypes.addressof(accent), ctypes.sizeof(accent))
        ok = ctypes.windll.user32.SetWindowCompositionAttribute(hwnd, ctypes.byref(data))
        return bool(ok)
    except Exception:
        return False


class AmbientCanvas(QWidget):
    """Soft, layered gradients; actual window backdrop uses Windows acrylic."""
    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#F3F6FB"))
        for x, y, radius, color in (
            (self.width() * .76, self.height() * .06, 410, (183, 216, 255, 135)),
            (self.width() * .07, self.height() * .9, 370, (212, 236, 229, 120)),
            (self.width() * .55, self.height() * 1.05, 330, (229, 216, 250, 100)),
        ):
            g = QRadialGradient(QPointF(x, y), radius)
            g.setColorAt(0, QColor(*color))
            g.setColorAt(1, QColor(color[0], color[1], color[2], 0))
            p.fillRect(self.rect(), g)


class HeadphoneArt(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._pixmap = None
        self._fallback = False
        self.setMinimumHeight(275)

    def set_image(self, path: str) -> None:
        from PySide6.QtGui import QPixmap
        pix = QPixmap(path)
        if not pix.isNull():
            # Sony's cloud images leave a large transparent safety margin.
            # Trim it so the product remains prominent at desktop sizes.
            image = pix.toImage()
            left, top, right, bottom = image.width(), image.height(), 0, 0
            for y in range(image.height()):
                for x in range(image.width()):
                    if (image.pixel(x, y) >> 24) > 10:
                        left, right = min(left, x), max(right, x)
                        top, bottom = min(top, y), max(bottom, y)
            if right > left and bottom > top:
                pix = pix.copy(left, top, right - left + 1, bottom - top + 1)
            self._pixmap = pix
            self._fallback = False
        else:
            self._fallback = True
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = self.rect()
        g = QRadialGradient(QPointF(r.center().x(), r.height() * .52), r.height() * .62)
        g.setColorAt(0, QColor(255, 255, 255, 235))
        g.setColorAt(.72, QColor(255, 255, 255, 45))
        g.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillRect(r, g)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(31, 55, 84, 23))
        p.drawEllipse(QRectF(r.width() * .21, r.height() * .88, r.width() * .58, 20))
        if self._pixmap is not None:
            target = self._pixmap.size().scaled(r.width() - 20, r.height() - 15, Qt.KeepAspectRatio)
            x = (r.width() - target.width()) / 2
            y = (r.height() - target.height()) / 2
            p.drawPixmap(QRectF(x, y, target.width(), target.height()).toRect(), self._pixmap)
        elif self._fallback:
            self._draw_headphones(p, r)

    def _draw_headphones(self, p: QPainter, r) -> None:
        p.translate(r.center().x(), r.center().y() - 10)
        scale = min(r.width(), r.height()) / 350
        p.scale(scale, scale)
        grad = QLinearGradient(-130, -130, 100, 130)
        grad.setColorAt(0, QColor("#57677B"))
        grad.setColorAt(.48, QColor("#1F2B3A"))
        grad.setColorAt(1, QColor("#0F1722"))
        p.setBrush(Qt.NoBrush)
        p.setPen(QColor("#253243"))
        pen = p.pen()
        pen.setWidth(26)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        from PySide6.QtGui import QPainterPath
        path = QPainterPath(QPointF(-116, 45))
        path.cubicTo(QPointF(-148, -120), QPointF(148, -120), QPointF(116, 45))
        p.drawPath(path)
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

