"""Sound Connect for Windows - PySide6 front end."""

from __future__ import annotations

import queue
import threading
import time
from typing import Callable, Optional

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSlider,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from . import sony_mdr
from .discover import BtDevice, list_devices

ACCENT = "#0A84FF"
ACCENT_DIM = "#1C5FA8"
OK = "#30D158"
WARN = "#FF9F0A"
ERR = "#FF453A"

EQ_BANDS_XM6 = ["31", "62", "125", "250", "500", "1k", "2k", "4k", "8k", "16k"]
EQ_BANDS_XM5 = ["CLEAR BASS", "400", "1k", "2.5k", "6.3k", "16k"]

PRESET_NAMES = {
    0x00: "关闭",
    0x10: "Bright",
    0x11: "Excited",
    0x12: "Mellow",
    0x13: "Relaxed",
    0x14: "Vocal",
    0x15: "Treble Boost",
    0x16: "Bass Boost",
    0x17: "Speech",
    0x30: "Heavy",
    0x31: "Clear",
    0x32: "Hard",
    0x33: "Soft",
    0xA0: "手动",
    0xA1: "自定义 1",
    0xA2: "自定义 2",
}


class Worker(QObject):
    """Runs every blocking MDR call on a single dedicated thread."""

    result = Signal(str, object)
    failed = Signal(str, str)
    log = Signal(str, str)
    state = Signal(str, object)

    def __init__(self) -> None:
        super().__init__()
        self._q: "queue.Queue[Optional[tuple]]" = queue.Queue()
        self.client = sony_mdr.SonyMdrClient(on_notify=self._on_notify)
        self._thread: Optional[threading.Thread] = None
        self._stop = False
        self.connected = False

    # -------------------------------------------------------------- lifecycle
    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop = True
        self._q.put(None)
        try:
            self.client.close()
        except Exception:
            pass

    def submit(self, tag: str, fn: Callable) -> None:
        self._q.put((tag, fn))

    # ------------------------------------------------------------------ thread
    def _run(self) -> None:
        while not self._stop:
            try:
                item = self._q.get(timeout=0.5)
            except queue.Empty:
                continue
            if item is None:
                break
            tag, fn = item
            try:
                value = fn()
            except Exception as exc:
                self.failed.emit(tag, f"{type(exc).__name__}: {exc}")
            else:
                self.result.emit(tag, value)

    def _on_notify(self, payload: bytes) -> None:
        self.log.emit("RX", payload.hex(" ").upper())
        self.state.emit("notify", bytes(payload))


class BatteryRing(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.level: Optional[int] = None
        self.charging = False
        self.setMinimumSize(74, 74)
        self.setMaximumSize(74, 74)

    def set_state(self, level: Optional[int], charging: bool) -> None:
        self.level = level
        self.charging = charging
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(6, 6, -6, -6)
        p.setPen(QPen(QColor("#2C2C2E"), 6))
        p.drawEllipse(rect)
        if self.level is None:
            p.setPen(QColor("#8E8E93"))
            f = QFont()
            f.setPointSize(9)
            p.setFont(f)
            p.drawText(rect, Qt.AlignCenter, "--")
            return
        color = OK if self.charging else ACCENT
        p.setPen(QPen(QColor(color), 6, Qt.SolidLine, Qt.RoundCap))
        span = int(-360 * 16 * (self.level / 100.0))
        p.drawArc(rect, 90 * 16, span)
        p.setPen(QColor("#FFFFFF"))
        f = QFont()
        f.setPointSize(13)
        f.setBold(True)
        p.setFont(f)
        p.drawText(rect, Qt.AlignCenter, f"{self.level}")


class ModeButton(QPushButton):
    def __init__(self, title: str, subtitle: str) -> None:
        super().__init__()
        self.title = title
        self.subtitle = subtitle
        self.active = False
        self.setCheckable(True)
        self.setMinimumHeight(92)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(1, 1, -1, -1)
        if self.active:
            p.setBrush(QColor(ACCENT_DIM))
            p.setPen(QPen(QColor(ACCENT), 2))
        else:
            p.setBrush(QColor("#1C1C1E"))
            p.setPen(QPen(QColor("#3A3A3C"), 1))
        p.drawRoundedRect(rect, 12, 12)

        p.setPen(QColor("#FFFFFF") if self.active else QColor("#C7C7CC"))
        f = QFont()
        f.setPointSize(12)
        f.setBold(True)
        p.setFont(f)
        p.drawText(
            rect.adjusted(0, 14, 0, -34), Qt.AlignHCenter | Qt.AlignTop, self.title
        )
        p.setPen(QColor("#D0E4FF") if self.active else QColor("#8E8E93"))
        f2 = QFont()
        f2.setPointSize(8)
        p.setFont(f2)
        p.drawText(
            rect.adjusted(6, 0, -6, -12), Qt.AlignHCenter | Qt.AlignBottom, self.subtitle
        )


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Sound Connect")
        self.resize(820, 700)
        self.setMinimumSize(720, 620)

        self.devices: list[BtDevice] = []
        self.device: Optional[BtDevice] = None
        self.model = ""
        self.noise = sony_mdr.NoiseState()
        self.eq = sony_mdr.EqState()
        self.bands: list[int] = []
        self.band_names: list[str] = EQ_BANDS_XM6
        self.band_sliders: list[QSlider] = []
        self.band_labels: list[QLabel] = []
        self.band_count = len(EQ_BANDS_XM6)
        self.band_max = 12
        self.band_offset = 6
        self._busy = False
        self._building = False

        self.worker = Worker()
        self.worker.result.connect(self._on_result)
        self.worker.failed.connect(self._on_failed)
        self.worker.log.connect(self._log)
        self.worker.state.connect(self._on_state)
        self.worker.start()

        self._build()
        self._apply_theme()
        self._rebuild_band_widgets()
        self._rebuild_presets()
        self.refresh_devices()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)
        self.timer.start(6000)

    # ------------------------------------------------------------------ layout
    def _build(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        layout = QVBoxLayout(root)
        layout.setContentsMargins(18, 16, 18, 12)
        layout.setSpacing(12)

        # --- header -------------------------------------------------------
        header = QFrame()
        header.setObjectName("card")
        h = QHBoxLayout(header)
        h.setContentsMargins(16, 12, 16, 12)

        self.dot = QLabel("●")
        self.dot.setStyleSheet(f"color: {ERR}; font-size: 14pt;")

        left = QVBoxLayout()
        left.setSpacing(2)
        self.lbl_model = QLabel("未连接")
        self.lbl_model.setObjectName("h1")
        self.lbl_sub = QLabel("正在扫描已配对的蓝牙设备…")
        self.lbl_sub.setObjectName("sub")
        left.addWidget(self.lbl_model)
        left.addWidget(self.lbl_sub)
        self.lbl_battery_detail = QLabel("电量 —")
        self.lbl_battery_detail.setObjectName("sub")
        left.addWidget(self.lbl_battery_detail)

        h.addWidget(self.dot)
        h.addSpacing(6)
        h.addLayout(left, 1)

        self.ring = BatteryRing()
        h.addWidget(self.ring)

        self.btn_connect = QPushButton("连接")
        self.btn_connect.setObjectName("primary")
        self.btn_connect.setFixedWidth(96)
        self.btn_connect.setFixedHeight(38)
        self.btn_connect.clicked.connect(self.connect_device)
        h.addSpacing(10)
        h.addWidget(self.btn_connect)
        layout.addWidget(header)

        # --- device picker ------------------------------------------------
        pick = QFrame()
        pick.setObjectName("card")
        ph = QHBoxLayout(pick)
        ph.setContentsMargins(12, 8, 12, 8)
        ph.addWidget(QLabel("设备"))
        self.combo = QComboBox()
        self.combo.setMinimumWidth(360)
        ph.addWidget(self.combo, 1)
        btn_scan = QPushButton("重新扫描")
        btn_scan.clicked.connect(self.refresh_devices)
        ph.addWidget(btn_scan)
        layout.addWidget(pick)

        # --- tabs ---------------------------------------------------------
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_noise_tab(), "降噪 / 环境音")
        self.tabs.addTab(self._build_eq_tab(), "等化器")
        self.tabs.addTab(self._build_info_tab(), "连接日志")
        layout.addWidget(self.tabs, 1)

        self.setCentralWidget(root)

    def _build_noise_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(6, 14, 6, 6)
        v.setSpacing(14)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.btn_nc = ModeButton("降噪", "Noise Cancelling")
        self.btn_amb = ModeButton("环境音", "Ambient Sound")
        self.btn_off = ModeButton("关闭", "Off")
        for b in (self.btn_nc, self.btn_amb, self.btn_off):
            row.addWidget(b, 1)
        self.btn_nc.clicked.connect(lambda: self.set_mode(0))
        self.btn_amb.clicked.connect(lambda: self.set_mode(1))
        self.btn_off.clicked.connect(lambda: self.set_mode(-1))
        v.addLayout(row)

        level_card = QFrame()
        level_card.setObjectName("card")
        lv = QVBoxLayout(level_card)
        lv.setContentsMargins(16, 12, 16, 14)
        head = QHBoxLayout()
        head.addWidget(QLabel("环境音强度"))
        head.addStretch(1)
        self.lbl_level = QLabel("20")
        self.lbl_level.setObjectName("mono")
        head.addWidget(self.lbl_level)
        lv.addLayout(head)
        self.slider_level = QSlider(Qt.Horizontal)
        self.slider_level.setRange(1, 20)
        self.slider_level.setValue(20)
        self.slider_level.valueChanged.connect(
            lambda v_: self.lbl_level.setText(str(v_))
        )
        self.slider_level.sliderReleased.connect(self._apply_level)
        lv.addWidget(self.slider_level)
        v.addWidget(level_card)

        opts = QFrame()
        opts.setObjectName("card")
        ov = QVBoxLayout(opts)
        ov.setContentsMargins(16, 10, 16, 12)
        self.chk_voice = QCheckBox("专注人声（环境音模式下突出说话声）")
        self.chk_voice.toggled.connect(self._on_voice_toggled)
        ov.addWidget(self.chk_voice)
        self.chk_auto = QCheckBox("自动环境音（XM6，随环境自动调节）")
        self.chk_auto.toggled.connect(self._on_auto_toggled)
        ov.addWidget(self.chk_auto)
        v.addWidget(opts)
        v.addStretch(1)

        self.lbl_noise_state = QLabel("—")
        self.lbl_noise_state.setObjectName("sub")
        self.lbl_noise_state.setAlignment(Qt.AlignCenter)
        v.addWidget(self.lbl_noise_state)
        return w

    def _build_eq_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(6, 14, 6, 6)
        v.setSpacing(12)

        top = QHBoxLayout()
        top.addWidget(QLabel("预设"))
        self.combo_preset = QComboBox()
        self.combo_preset.setMinimumWidth(200)
        self.combo_preset.currentIndexChanged.connect(self._on_preset_changed)
        top.addWidget(self.combo_preset)
        top.addStretch(1)
        self.btn_eq_apply = QPushButton("应用频段")
        self.btn_eq_apply.setObjectName("primary")
        self.btn_eq_apply.clicked.connect(self.apply_bands)
        top.addWidget(self.btn_eq_apply)
        v.addLayout(top)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        self.eq_host = QWidget()
        self.eq_host.setObjectName("eqHost")
        self.eq_grid = QGridLayout(self.eq_host)
        self.eq_grid.setContentsMargins(8, 8, 8, 8)
        self.eq_grid.setVerticalSpacing(4)
        scroll.setWidget(self.eq_host)
        v.addWidget(scroll, 1)
        return w

    def _build_info_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(6, 14, 6, 6)
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setObjectName("log")
        v.addWidget(self.log_view)
        return w

    def _apply_theme(self) -> None:
        self.setStyleSheet(
            f"""
            QWidget#root {{ background: #0B0B0D; }}
            QLabel {{ color: #E5E5EA; font-size: 10pt; }}
            QLabel#h1 {{ font-size: 15pt; font-weight: 600; }}
            QLabel#sub {{ color: #8E8E93; font-size: 9pt; }}
            QLabel#mono {{ font-family: Consolas; color: {ACCENT}; font-size: 11pt; }}
            QFrame#card {{ background: #151517; border: 1px solid #26262A; border-radius: 12px; }}
            QPushButton {{
                background: #1C1C1E; color: #E5E5EA; border: 1px solid #3A3A3C;
                border-radius: 9px; padding: 7px 14px; font-size: 10pt;
            }}
            QPushButton:hover {{ background: #242427; }}
            QPushButton:disabled {{ color: #5A5A5E; }}
            QPushButton#primary {{ background: {ACCENT}; color: white; border: none; font-weight: 600; }}
            QPushButton#primary:hover {{ background: #3395FF; }}
            QPushButton#primary:disabled {{ background: #1C3A5A; color: #7A9BBF; }}
            QComboBox {{
                background: #1C1C1E; color: #E5E5EA; border: 1px solid #3A3A3C;
                border-radius: 8px; padding: 5px 10px;
            }}
            QComboBox QAbstractItemView {{ background: #1C1C1E; color: #E5E5EA;
                selection-background-color: {ACCENT}; }}
            QTabWidget::pane {{ border: 1px solid #26262A; border-radius: 12px; background: #111113; }}
            QTabBar::tab {{
                background: transparent; color: #8E8E93; padding: 8px 18px;
                border-top-left-radius: 8px; border-top-right-radius: 8px;
            }}
            QTabBar::tab:selected {{ color: #FFFFFF; background: #1C1C1E; }}
            QCheckBox {{ color: #E5E5EA; spacing: 8px; }}
            QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px;
                border: 1px solid #4A4A4E; background: #1C1C1E; }}
            QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
            QSlider::groove:horizontal {{ height: 4px; background: #2C2C2E; border-radius: 2px; }}
            QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
            QSlider::handle:horizontal {{
                background: white; width: 14px; height: 14px; margin: -6px 0;
                border-radius: 7px;
            }}
            QTextEdit#log {{
                background: #0E0E10; color: #9BE28F; border: 1px solid #26262A;
                border-radius: 10px; font-family: Consolas; font-size: 9pt;
            }}
            QScrollArea {{ background: transparent; border: none; }}
            QScrollArea > QWidget > QWidget {{ background: transparent; }}
            QWidget#eqHost {{ background: transparent; }}
            """
        )

    # ------------------------------------------------------------------- utils
    def _log(self, direction: str, text: str) -> None:
        stamp = time.strftime("%H:%M:%S")
        self.log_view.append(f"[{stamp}] {direction:>6}  {text}")

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.btn_connect.setEnabled(not busy)

    # ----------------------------------------------------------------- devices
    def refresh_devices(self) -> None:
        self.devices = list_devices()
        self.combo.clear()
        for dev in self.devices:
            flags = []
            if dev.connected:
                flags.append("已连接")
            if dev.is_sony_headphone:
                flags.append("Sony")
            tag = f"  [{' / '.join(flags)}]" if flags else ""
            self.combo.addItem(f"{dev.name}{tag}   {dev.address}", dev)
        preferred = next(
            (d for d in self.devices if d.connected and d.is_sony_headphone), None
        ) or next((d for d in self.devices if d.connected), None)
        if preferred is not None:
            idx = self.combo.findData(preferred)
            if idx >= 0:
                self.combo.setCurrentIndex(idx)
        if not self.devices:
            self.lbl_sub.setText("未找到已配对的蓝牙设备")
        else:
            self.lbl_sub.setText(
                f"发现 {len(self.devices)} 个已配对设备，选择后点击连接"
            )

    def connect_device(self) -> None:
        dev: Optional[BtDevice] = self.combo.currentData()
        if dev is None:
            return
        self.device = dev
        self._set_busy(True)
        self.dot.setStyleSheet(f"color: {WARN}; font-size: 14pt;")
        self.lbl_sub.setText("正在连接…")
        self._log("INFO", f"连接 {dev.name} ({dev.address})")

        def job():
            self.worker.client.connect(dev.address, timeout=12.0)
            return (
                self.worker.client.device_name,
                self.worker.client.protocol_reply,
            )

        self.worker.submit("connect", job)

    # --------------------------------------------------------------- callbacks
    def _on_result(self, tag: str, value) -> None:
        if tag == "connect":
            name, proto = value
            self.model = name or (self.device.name if self.device else "")
            self.dot.setStyleSheet(f"color: {OK}; font-size: 14pt;")
            self.lbl_model.setText(self.model or "已连接")
            self.lbl_sub.setText(
                f"{self.device.address if self.device else ''} · 协议 "
                f"{proto.hex(' ').upper() if proto else '—'}"
            )
            self.btn_connect.setText("断开")
            try:
                self.btn_connect.clicked.disconnect()
            except RuntimeError:
                pass
            self.btn_connect.clicked.connect(self.disconnect_device)
            self._set_busy(False)
            self._log("INFO", f"已连接，型号 {self.model}")
            self._setup_model_ui()
            self.refresh_all()
        elif tag == "battery":
            st: sony_mdr.BatteryState = value
            self.ring.set_state(st.level, st.charging == 1)
            self.lbl_battery_detail.setText(
                f"电量 {st.level}% · {st.charging_text}"
                + (f" · 阈值 {st.threshold}%" if st.threshold is not None else "")
            )
        elif tag == "noise":
            self.noise = value
            self._render_noise()
        elif tag == "eq":
            self.eq = value
            self._render_eq()
        elif tag == "mode":
            self._log("INFO", "降噪模式已更新")
            self.refresh_noise()
        elif tag == "level":
            self._log("INFO", "环境音强度已更新")
            self.refresh_noise()
        elif tag == "preset":
            self._log("INFO", "等化器预设已更新")
            self.refresh_eq()
        elif tag == "bands":
            self._log("INFO", str(value))
            self.refresh_eq()
        elif tag == "disconnect":
            self._on_disconnected()

    def _on_failed(self, tag: str, message: str) -> None:
        self._set_busy(False)
        self._log("ERROR", f"{tag}: {message}")
        if tag == "connect":
            self.dot.setStyleSheet(f"color: {ERR}; font-size: 14pt;")
            self.lbl_sub.setText(f"连接失败：{message}")
            self.lbl_model.setText("未连接")

    def _on_state(self, tag: str, payload: bytes) -> None:
        if tag != "notify":
            return
        battery = sony_mdr.parse_battery_notify(payload)
        if battery is not None:
            self.ring.set_state(battery.level, battery.charging == 1)
            self.lbl_battery_detail.setText(
                f"电量 {battery.level}% · {battery.charging_text}"
            )
            return
        if payload and payload[0] in (0x67, 0x69):
            self.noise = sony_mdr.parse_noise(payload)
            self._render_noise()
        elif payload and payload[0] in (0x57, 0x59):
            self.eq = sony_mdr.parse_eq(payload)
            self._render_eq()

    # ------------------------------------------------------------------ actions
    def disconnect_device(self) -> None:
        self._set_busy(True)

        def job():
            self.worker.client.close()
            return True

        self.worker.submit("disconnect", job)

    def _on_disconnected(self) -> None:
        self._set_busy(False)
        self.dot.setStyleSheet(f"color: {ERR}; font-size: 14pt;")
        self.lbl_model.setText("未连接")
        self.lbl_sub.setText("已断开")
        self.btn_connect.setText("连接")
        try:
            self.btn_connect.clicked.disconnect()
        except RuntimeError:
            pass
        self.btn_connect.clicked.connect(self.connect_device)
        self.ring.set_state(None, False)

    def refresh_all(self) -> None:
        self.refresh_battery()
        self.refresh_noise()
        self.refresh_eq()

    def refresh_battery(self) -> None:
        if not self.worker.client.connected:
            return
        self.worker.submit("battery", self.worker.client.get_battery)

    def refresh_noise(self) -> None:
        if not self.worker.client.connected:
            return
        self.worker.submit("noise", self.worker.client.get_noise)

    def refresh_eq(self) -> None:
        if not self.worker.client.connected:
            return
        self.worker.submit("eq", self.worker.client.get_eq)

    def _poll(self) -> None:
        if not self.worker.client.connected or self._busy:
            return
        self.refresh_battery()

    def _setup_model_ui(self) -> None:
        is_xm6 = "XM6" in self.model.upper()
        names = EQ_BANDS_XM6 if is_xm6 else EQ_BANDS_XM5
        self.band_names = names
        self.band_count = len(names)
        self.band_max = 12 if is_xm6 else 20
        self.band_offset = 6 if is_xm6 else 10
        self.chk_auto.setVisible(is_xm6)
        self._rebuild_band_widgets()
        self._rebuild_presets()

    def _rebuild_presets(self) -> None:
        self._building = True
        self.combo_preset.clear()
        is_xm6 = "XM6" in self.model.upper()
        allowed = (
            (0x00, 0x30, 0x31, 0x32, 0x33, 0xA0, 0xA1, 0xA2)
            if is_xm6
            else (0x00, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0xA0, 0xA1, 0xA2)
        )
        for code in allowed:
            name = PRESET_NAMES.get(code, f"0x{code:02X}")
            self.combo_preset.addItem(f"{name}  ·  0x{code:02X}", code)
        self._building = False

    def _rebuild_band_widgets(self) -> None:
        while self.eq_grid.count():
            item = self.eq_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.band_sliders = []
        self.band_labels = []
        for row, name in enumerate(getattr(self, "band_names", [])):
            lab = QLabel(name)
            lab.setFixedWidth(96)
            lab.setStyleSheet("color:#8E8E93; font-size:9pt;")
            slider = QSlider(Qt.Horizontal)
            slider.setRange(0, self.band_max)
            slider.setValue(self.band_offset)
            val = QLabel("0 dB")
            val.setFixedWidth(56)
            val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            val.setStyleSheet(f"color:{ACCENT}; font-family:Consolas;")
            slider.valueChanged.connect(
                lambda v_, lbl=val, off=self.band_offset: lbl.setText(
                    f"{v_ - off:+d} dB"
                )
            )
            self.eq_grid.addWidget(lab, row, 0)
            self.eq_grid.addWidget(slider, row, 1)
            self.eq_grid.addWidget(val, row, 2)
            self.band_sliders.append(slider)
            self.band_labels.append(val)
        self.eq_grid.setColumnStretch(1, 1)

    # ------------------------------------------------------------------ render
    def _render_noise(self) -> None:
        st = self.noise
        active_nc = bool(st.total_on) and st.mode == 0
        active_amb = bool(st.total_on) and st.mode == 1
        self.btn_nc.active = active_nc
        self.btn_amb.active = active_amb
        self.btn_off.active = not st.total_on
        for b in (self.btn_nc, self.btn_amb, self.btn_off):
            b.update()
        self.chk_voice.blockSignals(True)
        self.chk_voice.setChecked(bool(st.voice))
        self.chk_voice.blockSignals(False)
        self.chk_auto.blockSignals(True)
        self.chk_auto.setChecked(bool(st.auto_ambient))
        self.chk_auto.blockSignals(False)
        self.slider_level.blockSignals(True)
        self.slider_level.setValue(max(1, min(20, st.level)))
        self.slider_level.blockSignals(False)
        self.lbl_level.setText(str(max(1, min(20, st.level))))
        self.lbl_noise_state.setText(
            f"当前：{st.label}"
            + (f" · 强度 {st.level}" if st.total_on and st.mode == 1 else "")
            + (" · 专注人声" if st.voice else "")
            + (" · 自动" if st.auto_ambient else "")
            + f"   (子类型 0x{st.subtype:02X})"
        )

    def _render_eq(self) -> None:
        eq = self.eq
        self._building = True
        idx = self.combo_preset.findData(eq.preset)
        if idx >= 0:
            self.combo_preset.setCurrentIndex(idx)
        self._building = False
        for i, slider in enumerate(self.band_sliders):
            if i < len(eq.bands):
                slider.blockSignals(True)
                slider.setValue(eq.bands[i])
                slider.blockSignals(False)
                self.band_labels[i].setText(f"{eq.bands[i] - self.band_offset:+d} dB")

    # ------------------------------------------------------------------- writes
    def set_mode(self, mode: int) -> None:
        if not self.worker.client.connected:
            return
        st = self.noise
        on = 0 if mode < 0 else 1
        payload_mode = st.mode if mode < 0 else mode
        level = max(1, min(20, self.slider_level.value()))
        label = {0: "降噪", 1: "环境音"}.get(mode, "关闭")
        self._log("INFO", f"设置模式 → {label}")

        def job():
            self.worker.client.set_noise(
                mode=payload_mode,
                level=level,
                voice=int(self.chk_voice.isChecked()),
                auto_ambient=int(self.chk_auto.isChecked()),
                sensitivity=st.sensitivity,
                on=on,
                subtype=st.subtype,
            )
            return True

        self.worker.submit("mode", job)

    def _apply_level(self) -> None:
        if not self.worker.client.connected:
            return
        st = self.noise
        level = self.slider_level.value()

        def job():
            self.worker.client.set_noise(
                mode=1,
                level=level,
                voice=int(self.chk_voice.isChecked()),
                auto_ambient=int(self.chk_auto.isChecked()),
                sensitivity=st.sensitivity,
                on=1,
                subtype=st.subtype,
            )
            return True

        self.worker.submit("level", job)

    def _on_voice_toggled(self, checked: bool) -> None:
        if self._building or not self.worker.client.connected:
            return
        st = self.noise
        if not st.total_on:
            return

        def job():
            self.worker.client.set_noise(
                mode=st.mode,
                level=st.level,
                voice=int(checked),
                auto_ambient=st.auto_ambient,
                sensitivity=st.sensitivity,
                on=1,
                subtype=st.subtype,
            )
            return True

        self.worker.submit("mode", job)

    def _on_auto_toggled(self, checked: bool) -> None:
        if self._building or not self.worker.client.connected:
            return
        st = self.noise
        if not st.total_on:
            return

        def job():
            self.worker.client.set_noise(
                mode=st.mode,
                level=st.level,
                voice=st.voice,
                auto_ambient=int(checked),
                sensitivity=st.sensitivity,
                on=1,
                subtype=st.subtype,
            )
            return True

        self.worker.submit("mode", job)

    def _on_preset_changed(self, index: int) -> None:
        if self._building or not self.worker.client.connected:
            return
        code = self.combo_preset.itemData(index)
        if code is None:
            return
        self._log("INFO", f"切换等化器预设 0x{code:02X}")

        def job():
            self.worker.client.set_eq_preset(int(code))
            return True

        self.worker.submit("preset", job)

    def apply_bands(self) -> None:
        if not self.worker.client.connected:
            return
        values = [s.value() for s in self.band_sliders]
        preset = self.combo_preset.currentData()
        if preset not in (0xA0, 0xA1, 0xA2):
            preset = 0xA0
        self._log("INFO", f"写入频段 → 0x{preset:02X} {values}")

        def job():
            return self.worker.client.set_eq_bands_smart(
                int(preset), values, current=self.eq
            )

        self.worker.submit("bands", job)

    def closeEvent(self, event) -> None:  # noqa: N802
        self.timer.stop()
        self.worker.stop()
        super().closeEvent(event)


def main() -> int:
    import sys

    app = QApplication(sys.argv)
    app.setApplicationName("Sound Connect")
    win = MainWindow()
    win.show()
    return app.exec()
