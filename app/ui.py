"""Sound Connect desktop: quiet, modern and built for Windows."""

from __future__ import annotations

import queue
import threading
import time
from typing import Callable, Optional

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication, QComboBox, QHBoxLayout, QLabel, QMainWindow, QPushButton,
    QGridLayout, QScrollArea, QSlider, QStackedWidget, QTextEdit, QVBoxLayout, QWidget,
)

from . import experimental, features, sony_mdr
from .features import CODEC_NAMES
from .backdrop import (
    AmbientCanvas, HeadphoneArt, WindowChrome, apply_window_backdrop,
    bind_backdrop, refresh_backdrop,
)
from .design import Card, Pill, apply_fonts, style, svg_icon
from .glass import GlassSwitch, LiquidActionButton, LiquidNavButton
from .discover import BtDevice, list_devices
from .protocol_info import COLOURS, product_image
from .theme import THEME
from .widgets import (
    BatteryGauge, DeviceRow, Equalizer, KeyValue, LiquidModeTile, SettingRow,
)


PRESET_NAMES = {
    0x00: "关闭", 0x10: "Bright", 0x11: "Excited", 0x12: "Mellow",
    0x13: "Relaxed", 0x14: "Vocal", 0x15: "Treble Boost",
    0x16: "Bass Boost", 0x17: "Speech", 0x30: "Heavy", 0x31: "Clear",
    0x32: "Hard", 0x33: "Soft", 0xA0: "手动", 0xA1: "自定义 1", 0xA2: "自定义 2",
}


class Worker(QObject):
    result = Signal(str, object)
    failed = Signal(str, str)
    log = Signal(str, str)
    state = Signal(str, object)

    def __init__(self):
        super().__init__()
        self._q = queue.Queue()
        self.client = sony_mdr.SonyMdrClient(on_notify=self._on_notify)
        self._stop = False

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def stop(self):
        self._stop = True
        self._q.put(None)
        self.client.close()

    def submit(self, tag: str, fn: Callable):
        self._q.put((tag, fn))

    def _run(self):
        while not self._stop:
            try:
                item = self._q.get(timeout=.5)
            except queue.Empty:
                continue
            if item is None:
                break
            tag, fn = item
            try:
                self.result.emit(tag, fn())
            except Exception as exc:
                self.failed.emit(tag, f"{type(exc).__name__}: {exc}")

    def _on_notify(self, payload):
        self.log.emit("RX", payload.hex(" ").upper())
        self.state.emit("notify", bytes(payload))


class NavigationButton(QPushButton):
    """Kept for compatibility; the live sidebar uses LiquidNavButton."""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sound Connect")
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(1100, 780)
        self.setMinimumSize(980, 690)
        self.devices: list[BtDevice] = []
        self.device: Optional[BtDevice] = None
        self.model = ""
        self.is_v1 = False
        self.noise = sony_mdr.NoiseState()
        self.eq = sony_mdr.EqState()
        self.extra_states = {}
        self.feature_toggles = {}
        self.feature_controls = {}
        self._control_loading = True
        self._busy = False
        self._last_image_color = None
        self._building = False
        self.worker = Worker()
        self.worker.result.connect(self._on_result)
        self.worker.failed.connect(self._on_failed)
        self.worker.log.connect(self._log)
        self.worker.state.connect(self._on_state)
        self.worker.start()
        self._build()
        self.setStyleSheet(style())
        THEME.changed.connect(self._on_theme_changed)
        self.refresh_devices()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)
        self.timer.start(8000)

    def _build(self):
        shell = QWidget()
        shell.setObjectName("AppRoot")
        shell_layout = QVBoxLayout(shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)
        self.chrome = WindowChrome("Sound Connect")
        self.chrome.minimize.connect(self.showMinimized)
        self.chrome.maximize.connect(
            lambda: self.showNormal() if self.isMaximized() else self.showMaximized())
        self.chrome.close.connect(self.close)
        self.chrome.theme.connect(self._cycle_theme)
        shell_layout.addWidget(self.chrome)
        self.canvas = AmbientCanvas()
        bind_backdrop(self.canvas)
        shell_layout.addWidget(self.canvas, 1)
        root = self.canvas
        root.setObjectName("AppRoot")
        main = QHBoxLayout(root)
        main.setContentsMargins(22, 14, 24, 22)
        main.setSpacing(24)
        side = QVBoxLayout()
        side.setSpacing(8)
        brand = QHBoxLayout()
        brand.setSpacing(12)
        logo = QLabel()
        self.logo = logo
        logo.setPixmap(svg_icon("headphones", THEME.theme.ink, 30).pixmap(30, 30))
        brand.addWidget(logo)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        name = QLabel("Sound Connect")
        name.setObjectName("BrandName")
        titles.addWidget(name)
        sub = QLabel("FOR WINDOWS")
        sub.setObjectName("Eyebrow")
        titles.addWidget(sub)
        brand.addLayout(titles)
        side.addLayout(brand)
        side.addSpacing(32)
        self.nav = []
        for i, (icon, title) in enumerate((("home", "首页"), ("sound", "声音控制"), ("sliders", "等化器"), ("sparkle", "更多功能"), ("settings", "设备与日志"))):
            button = LiquidNavButton(icon, title)
            button.clicked.connect(lambda checked=False, i=i: self._navigate(i))
            side.addWidget(button)
            self.nav.append(button)
        side.addStretch()
        tip = Card(padding=15)
        tip.layout.setSpacing(8)
        icon = QLabel()
        self.tip_icon = icon
        icon.setPixmap(svg_icon("bluetooth", THEME.theme.blue, 19).pixmap(19, 19))
        tip.layout.addWidget(icon)
        label = QLabel("将耳机通过 Windows 蓝牙连接，\n剩下的交给我们。")
        label.setObjectName("Muted")
        label.setWordWrap(True)
        tip.layout.addWidget(label)
        side.addWidget(tip)
        self._build_theme_switch(side)
        version = QLabel("SOUND CONNECT  ·  V2")
        version.setObjectName("Muted")
        side.addWidget(version)
        main.addLayout(side)
        content = QVBoxLayout()
        content.setSpacing(16)
        top = QHBoxLayout()
        self.page_title = QLabel("你的耳机")
        self.page_title.setObjectName("PageTitle")
        top.addWidget(self.page_title)
        top.addStretch()
        self.connection_pill = Pill()
        self.connection_pill.set_state("idle", "●  未连接")
        top.addWidget(self.connection_pill)
        content.addLayout(top)
        self.pages = QStackedWidget()
        self.pages.addWidget(self._home_page())
        self.pages.addWidget(self._noise_page())
        self.pages.addWidget(self._eq_page())
        self.pages.addWidget(self._features_page())
        self.pages.addWidget(self._settings_page())
        content.addWidget(self.pages, 1)
        main.addLayout(content, 1)
        self.setCentralWidget(shell)
        self._navigate(0)

    def _build_theme_switch(self, side):
        """Explicit light / dark / system switch under the sidebar tip."""
        row = QHBoxLayout()
        row.setSpacing(4)
        self.theme_chips = {}
        for mode, text in (("light", "浅色"), ("dark", "深色"), ("system", "自动")):
            chip = QPushButton(text)
            chip.setObjectName("ThemeChip")
            chip.setCheckable(True)
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda checked=False, m=mode: THEME.set_mode(m))
            row.addWidget(chip, 1)
            self.theme_chips[mode] = chip
        side.addLayout(row)
        self._sync_theme_chips()

    def _sync_theme_chips(self):
        for mode, chip in self.theme_chips.items():
            chip.setChecked(mode == THEME.mode)

    def _cycle_theme(self):
        THEME.cycle()
        self._log("INFO", f"外观：{THEME.label()}")

    def _on_theme_changed(self):
        """Repaint everything that caches colours; no widget is rebuilt."""
        t = THEME.theme
        self.setStyleSheet(style())
        self._apply_shell_fallback()
        refresh_backdrop()
        self.logo.setPixmap(svg_icon("headphones", t.ink, 30).pixmap(30, 30))
        self.tip_icon.setPixmap(svg_icon("bluetooth", t.blue, 19).pixmap(19, 19))
        self.scan_button.setIcon(svg_icon("refresh", t.muted, 16))
        self.connection_pill.restyle()
        for tile in (self.btn_nc, self.btn_amb, self.btn_off):
            tile.restyle()
        for nav in self.nav:
            nav.restyle()
        self._sync_theme_chips()
        self.chrome.update()
        for widget in self.findChildren(QWidget):
            widget.update()

    def showEvent(self, event):
        super().showEvent(event)
        if not getattr(self, "_backdrop_done", False):
            self._backdrop_done = True
            self._backdrop_status = apply_window_backdrop(self)
            if "不可用" in self._backdrop_status:
                self._solid_shell = True
                self._apply_shell_fallback()

    def _apply_shell_fallback(self):
        """No DWM backdrop (or an offscreen grab): paint a solid page colour."""
        if getattr(self, "_solid_shell", False):
            self.shell.setStyleSheet(f"QWidget#AppRoot {{ background: {THEME.theme.bg}; }}")

    def _scroll(self, content: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        return scroll

    def _home_page(self):
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        hero = Card(padding=24)
        row = QHBoxLayout()
        row.setSpacing(15)
        info = QVBoxLayout()
        info.setSpacing(10)
        eyebrow = QLabel("PERSONAL AUDIO, REFINED")
        eyebrow.setObjectName("Eyebrow")
        info.addWidget(eyebrow)
        self.lbl_model = QLabel("发现你的声音")
        self.lbl_model.setObjectName("HeroTitle")
        self.lbl_model.setWordWrap(True)
        info.addWidget(self.lbl_model)
        self.lbl_sub = QLabel("连接耳机，享受你的专属声音空间。")
        self.lbl_sub.setObjectName("Muted")
        self.lbl_sub.setWordWrap(True)
        info.addWidget(self.lbl_sub)
        info.addSpacing(12)
        controls = QHBoxLayout()
        self.btn_connect = LiquidActionButton("连接耳机")
        self.btn_connect.setIcon(svg_icon("bluetooth", "#FFFFFF", 17))
        self.btn_connect.clicked.connect(self.connect_device)
        controls.addWidget(self.btn_connect)
        self.gauge = BatteryGauge(compact=True)
        controls.addWidget(self.gauge)
        self.lbl_battery_detail = QLabel("电量等待读取")
        self.lbl_battery_detail.setObjectName("Muted")
        controls.addWidget(self.lbl_battery_detail)
        controls.addStretch()
        info.addLayout(controls)
        info.addStretch()
        row.addLayout(info, 4)
        self.art = HeadphoneArt()
        self.art.reset()
        row.addWidget(self.art, 6)
        hero.layout.addLayout(row, 1)
        layout.addWidget(hero, 1)
        modes = QHBoxLayout()
        modes.setSpacing(12)
        self.btn_nc = LiquidModeTile("shield", "降噪", "沉浸于每一个音符")
        self.btn_amb = LiquidModeTile("ambient", "环境音", "听见音乐，也听见世界")
        self.btn_off = LiquidModeTile("power", "关闭", "自然聆听，纯净如一")
        for b in self.btn_nc, self.btn_amb, self.btn_off:
            modes.addWidget(b, 1)
        self.btn_nc.clicked.connect(lambda: self.set_mode(0))
        self.btn_amb.clicked.connect(lambda: self.set_mode(1))
        self.btn_off.clicked.connect(lambda: self.set_mode(-1))
        layout.addLayout(modes)
        return host

    def _features_page(self):
        host = QWidget()
        grid = QGridLayout(host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        info = Card("设备信息", "直接从耳机读取，不依赖云端账户。")
        self.info_labels: dict[str, KeyValue] = {}
        fields = QGridLayout()
        fields.setHorizontalSpacing(24)
        fields.setVerticalSpacing(14)
        for i, key in enumerate((
            "设备名称", "固件版本", "机身颜色", "音频编解码",
            "连接模式", "语音提示音量",
        )):
            kv = KeyValue(key)
            self.info_labels[key] = kv
            fields.addWidget(kv, i // 2, i % 2)
        info.layout.addLayout(fields)
        self.lbl_extra_state = QLabel("连接后自动读取设备支持的设置")
        self.lbl_extra_state.setObjectName("Muted")
        info.layout.addWidget(self.lbl_extra_state)
        grid.addWidget(info, 0, 0)

        system = Card("系统状态", "固件里存在、官方 App 未暴露的开关，当前仅读取。")
        self.probe_labels: dict[str, KeyValue] = {}
        probes = QGridLayout()
        probes.setHorizontalSpacing(24)
        probes.setVerticalSpacing(14)
        for i, key in enumerate(("BGM 模式", "头部手势", "语音助手")):
            kv = KeyValue(key)
            self.probe_labels[key] = kv
            probes.addWidget(kv, i // 2, i % 2)
        system.layout.addLayout(probes)
        grid.addWidget(system, 0, 1)

        playback = Card("播放控制", "直接控制当前蓝牙音频，不影响系统其他声音设备。")
        self.play_state = QLabel("—")
        self.play_state.setObjectName("Muted")
        playback.layout.addWidget(self.play_state)
        row = QHBoxLayout()
        for action in ("上一曲", "播放", "暂停", "下一曲"):
            b = QPushButton(action)
            b.clicked.connect(lambda checked=False, a=action: self._play(a))
            row.addWidget(b)
        playback.layout.addLayout(row)
        volume = QSlider(Qt.Horizontal)
        volume.setRange(0, 255)
        volume.sliderReleased.connect(lambda: self._set_feature("volume", volume.value()))
        playback.layout.addWidget(SettingRow("耳机音量", "耳机原始音量（0–255）", volume))
        self.feature_controls["volume"] = volume
        grid.addWidget(playback, 1, 0)

        settings = Card("耳机设置", "所有开关均从耳机读取；写入后立即回读确认。")
        for key, title, detail in (
            ("wearing", "摘下时暂停", "佩戴检测：摘下自动暂停，戴上继续播放"),
            ("speak", "Speak-to-Chat", "开始说话时自动暂停音乐并开启环境音"),
            ("dsee", "DSEE", "数字声音增强引擎，提升压缩音频的音质"),
        ):
            toggle = GlassSwitch(title, detail)
            toggle.toggled.connect(lambda checked, key=key: self._set_feature(key, int(checked)))
            settings.layout.addWidget(toggle)
            self.feature_toggles[key] = toggle
        grid.addWidget(settings, 1, 1)

        power = Card("电源管理", "自动关机时间，由耳机保存并在离线时生效。")
        self.power_combo = QComboBox()
        for value, text in ((0, "5 分钟"), (1, "30 分钟"), (2, "60 分钟"), (3, "180 分钟"), (4, "15 分钟"), (0x10, "取下耳机后关闭"), (0x11, "关闭")):
            self.power_combo.addItem(text, value)
        self.power_combo.currentIndexChanged.connect(lambda i: self._set_feature("poweroff", self.power_combo.itemData(i)))
        power.layout.addWidget(SettingRow("未使用时自动关闭", "根据耳机当前模式调整", self.power_combo))
        grid.addWidget(power, 2, 0)

        sound2 = Card("空间音频", "360 度声音的上混处理（独立于 EQ）。")
        self.upmix_combo = QComboBox()
        for value, text in ((0, "关闭"), (1, "影院"), (2, "音乐"), (4, "标准"), (5, "语音")):
            self.upmix_combo.addItem(text, value)
        self.upmix_combo.currentIndexChanged.connect(lambda i: self._set_feature("upmix", self.upmix_combo.itemData(i)))
        sound2.layout.addWidget(SettingRow("上混模式", "把立体声扩展为空间声场", self.upmix_combo))
        grid.addWidget(sound2, 2, 1)

        wearing = Card("佩戴状态", "实时读取耳机的佩戴传感器。")
        self.wearing_state = QLabel("—")
        self.wearing_state.setObjectName("BodyStrong")
        wearing.layout.addWidget(self.wearing_state)
        grid.addWidget(wearing, 3, 0)

        voice = Card("语音提示", "独立于音乐音量的耳机语音提示。")
        self.voice_combo = QComboBox()
        for value, text in ((-2, "较低"), (-1, "低"), (0, "标准"), (1, "高"), (2, "较高")):
            self.voice_combo.addItem(text, value)
        self.voice_combo.currentIndexChanged.connect(lambda i: self._set_feature("voice", self.voice_combo.itemData(i)))
        voice.layout.addWidget(SettingRow("语音提示音量", "五档调节，设置后立即从耳机回读", self.voice_combo))
        grid.addWidget(voice, 3, 1)

        multi = Card("多点连接", "耳机当前记住的已配对设备。")
        self.multi_state = QLabel("—")
        self.multi_state.setObjectName("Muted")
        self.multi_state.setWordWrap(True)
        multi.layout.addWidget(self.multi_state)
        self.multi_list = QVBoxLayout()
        self.multi_list.setSpacing(4)
        multi.layout.addLayout(self.multi_list)
        grid.addWidget(multi, 4, 0, 1, 2)

        # Auto-power-off is omitted on XM6: firmware 3.1.5 acknowledges a
        # write but keeps returning 0x10/0x00, so we do not present it as working.
        grid.setRowStretch(5, 1)
        return self._scroll(host)

    def _noise_page(self):
        host = QWidget()
        v = QVBoxLayout(host)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(14)
        card = Card("环境声音控制", "在专注与感知之间，找到恰到好处的平衡。")
        self.slider_level = QSlider(Qt.Horizontal)
        self.slider_level.setRange(1, 20)
        self.lbl_level = QLabel("20")
        self.lbl_level.setObjectName("LevelValue")
        card.layout.addWidget(SettingRow("环境音强度", "1 更安静，20 更清晰", self.lbl_level))
        card.layout.addWidget(self.slider_level)
        self.slider_level.valueChanged.connect(lambda n: self.lbl_level.setText(str(n)))
        self.slider_level.sliderReleased.connect(self._apply_level)
        self.chk_voice = GlassSwitch("专注人声", "在环境音模式下，让对话更清晰")
        self.chk_voice.toggled.connect(self._on_voice_toggled)
        card.layout.addWidget(self.chk_voice)
        self.chk_auto = GlassSwitch("自适应环境音", "根据周围环境，自动调整环境音强度")
        self.chk_auto.toggled.connect(self._on_auto_toggled)
        card.layout.addWidget(self.chk_auto)
        self.sens_combo = QComboBox()
        for value, text in ((0, "标准"), (1, "高"), (2, "低")):
            self.sens_combo.addItem(text, value)
        self.sens_combo.currentIndexChanged.connect(lambda i: self._set_sensitivity(self.sens_combo.itemData(i)))
        card.layout.addWidget(SettingRow("自动环境音灵敏度", "调整自动环境音对周围声音的响应", self.sens_combo))
        v.addWidget(card)
        more = Card("为你的每一刻而调", "从通勤到专注工作，耳机会与你一起适应。")
        self.lbl_noise_state = QLabel("—")
        self.lbl_noise_state.setObjectName("Muted")
        more.layout.addWidget(self.lbl_noise_state)
        v.addWidget(more)
        v.addStretch()
        return self._scroll(host)

    def _eq_page(self):
        host = QWidget()
        v = QVBoxLayout(host)
        v.setContentsMargins(0, 0, 0, 0)
        card = Card("均衡器", "调节频率，让音乐听起来更像你。")
        row = QHBoxLayout()
        self.combo_preset = QComboBox()
        self.combo_preset.setMinimumWidth(200)
        self.combo_preset.currentIndexChanged.connect(self._on_preset_changed)
        row.addWidget(self.combo_preset)
        row.addStretch()
        reset = QPushButton("恢复平直")
        reset.clicked.connect(self._reset_eq)
        row.addWidget(reset)
        self.btn_eq_apply = QPushButton("保存自定义")
        self.btn_eq_apply.setObjectName("Primary")
        self.btn_eq_apply.clicked.connect(self.apply_bands)
        row.addWidget(self.btn_eq_apply)
        card.layout.addLayout(row)
        self.eq_widget = Equalizer(["31", "62", "125", "250", "500", "1k", "2k", "4k", "8k", "16k"])
        card.layout.addWidget(self.eq_widget)
        hint = QLabel("单位：dB  ·  更改预设即时生效，自定义频段请保存")
        hint.setObjectName("Muted")
        card.layout.addWidget(hint)
        v.addWidget(card)
        v.addStretch()
        return host

    def _settings_page(self):
        host = QWidget()
        v = QVBoxLayout(host)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(14)
        device = Card("蓝牙设备", "选择已配对的 Sony 耳机，Windows 需要先完成蓝牙连接。")
        row = QHBoxLayout()
        self.combo = QComboBox()
        self.combo.setMinimumWidth(300)
        row.addWidget(self.combo, 1)
        scan = QPushButton("重新扫描")
        self.scan_button = scan
        scan.setIcon(svg_icon("refresh", THEME.theme.muted, 16))
        scan.clicked.connect(self.refresh_devices)
        row.addWidget(scan)
        device.layout.addLayout(row)
        v.addWidget(device)
        log = Card("连接日志", "用于排查设备兼容性与协议问题。")
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        log.layout.addWidget(self.log_view)
        v.addWidget(log, 1)
        return host

    def _navigate(self, index):
        self.pages.setCurrentIndex(index)
        for i, nav in enumerate(self.nav):
            nav.setChecked(i == index)
            nav.restyle()
        self.page_title.setText(("你的耳机", "声音控制", "均衡器", "更多功能", "设备与日志")[index])

    def _log(self, direction, text):
        self.log_view.append(f"[{time.strftime('%H:%M:%S')}] {direction:>6}  {text}")

    def refresh_devices(self):
        self.devices = list_devices()
        self.combo.clear()
        for dev in self.devices:
            self.combo.addItem(f"{dev.name}  ·  {'已连接' if dev.connected else '已配对'}", dev)
        preferred = next((d for d in self.devices if d.connected and d.is_sony_headphone), None) or next((d for d in self.devices if d.connected), None)
        if preferred:
            idx = self.combo.findData(preferred)
            if idx >= 0:
                self.combo.setCurrentIndex(idx)
        if not self.worker.client.connected:
            self.lbl_sub.setText("连接耳机，享受你的专属声音空间。" if self.devices else "请先在 Windows 设置中配对并连接耳机。")
            self.lbl_model.setText("发现你的声音")

    def connect_device(self):
        if self.worker.client.connected:
            self._busy = True
            self.worker.submit("disconnect", self._disconnect_job)
            return
        dev = self.combo.currentData()
        if dev is None:
            self.refresh_devices()
            return
        self.device = dev
        self._busy = True
        self.btn_connect.setEnabled(False)
        self.connection_pill.set_state("busy", "●  正在连接")
        self.lbl_sub.setText("正在建立安全的蓝牙连接…")
        self._log("INFO", f"连接 {dev.name}")
        def job():
            self.worker.client.connect(dev.address, timeout=12)
            return self.worker.client.device_name, self.worker.client.protocol_reply
        self.worker.submit("connect", job)

    def _disconnect_job(self):
        self.worker.client.close()
        return True

    def _on_result(self, tag, value):
        if tag == "connect":
            self.model = value[0] or (self.device.name if self.device else "")
            self.lbl_model.setText(self.model or "你的耳机")
            self.lbl_sub.setText("已连接 · 随时调整你的聆听体验")
            self.connection_pill.set_state("ok", "●  已连接")
            self.btn_connect.setText("断开连接")
            self.btn_connect.setEnabled(True)
            self._busy = False
            self._update_product_art()
            self._setup_model_ui()
            self.art.reveal()
            self.refresh_all()
        elif tag == "battery":
            self.gauge.set_state(value.level, value.charging == 1)
            self.lbl_battery_detail.setText(f"电量 · {value.charging_text}")
        elif tag == "noise":
            self.noise = value
            self._render_noise()
        elif tag == "eq":
            self.eq = value
            self._render_eq()
        elif tag in ("mode", "level"):
            self.refresh_noise()
        elif tag == "preset":
            self.refresh_eq()
        elif tag == "bands":
            self._log("INFO", str(value))
            self.refresh_eq()
        elif tag == "disconnect":
            self._disconnected()
        elif tag.startswith("extra:"):
            self._log("EXTRA", str(value))
        elif tag.startswith("feature:"):
            self._render_feature(tag[8:], value)

    def _on_failed(self, tag, message):
        self._busy = False
        self.btn_connect.setEnabled(True)
        self._log("ERROR", f"{tag}: {message}")
        if tag == "connect":
            self.connection_pill.set_state("error", "●  连接失败")
            self.lbl_sub.setText(message)
        elif tag.startswith("extra:"):
            self.lbl_extra_state.setText(f"{tag[6:]} · 当前设备暂不支持")
        elif tag.startswith("feature:"):
            key = tag[8:]
            target = {
                "codec": self.info_labels["音频编解码"],
                "connection_mode": self.info_labels["连接模式"],
                "bgm": self.probe_labels["BGM 模式"],
                "head_gesture": self.probe_labels["头部手势"],
                "voice_assistant": self.probe_labels["语音助手"],
            }.get(key)
            if target is not None:
                # Read-only probes: say plainly that the headset did not answer
                # instead of leaving a dash the user cannot interpret.
                target.value.setText("耳机未响应")
                self._log("WARN", f"{key}: {message}")
            else:
                self.lbl_extra_state.setText(f"{key} · {message}")

    def _on_state(self, tag, payload):
        if tag != "notify":
            return
        battery = sony_mdr.parse_battery_notify(payload)
        if battery:
            self.gauge.set_state(battery.level, battery.charging == 1)
        elif payload and payload[0] in (0x67, 0x69):
            self.noise = sony_mdr.parse_noise(payload)
            self._render_noise()
        elif payload and payload[0] in (0x57, 0x59):
            self.eq = sony_mdr.parse_eq(payload)
            self._render_eq()

    def _disconnected(self):
        self._busy = False
        self.btn_connect.setEnabled(True)
        self.btn_connect.setText("连接耳机")
        self.connection_pill.set_state("idle", "●  未连接")
        self.lbl_sub.setText("已断开 · 点击按钮重新连接")
        self.gauge.set_state(None)
        self.art.reset()

    def refresh_all(self):
        self.refresh_battery()
        self.refresh_noise()
        self.refresh_eq()
        self.refresh_features()

    def refresh_features(self):
        queries = {
            "info": features.query_device_info,
            "playback": features.query_playback_status,
            "volume": features.query_volume,
            "wearing": features.query_wearing_detection,
            "speak": features.query_speak_to_chat,
            "dsee": features.query_dsee,
            "voice": features.query_voice_guidance,
            "poweroff": features.query_auto_power_off,
            "codec": features.query_audio_codec,
            "connection_mode": features.query_connection_mode,
            "upmix": experimental.query_upmix_cinema_mode,
            "wearing_status": experimental.query_wearing_status_live,
            "multipoint": experimental.query_multipoint_devices,
            "bgm": experimental.query_bgm_mode,
            "head_gesture": experimental.query_head_gesture,
            "voice_assistant": experimental.query_voice_assistant,
        }
        for key, fn in queries.items():
            self.worker.submit(f"feature:{key}", lambda fn=fn: fn(self.worker.client))

    def _render_feature(self, key, value):
        if key == "playback" and isinstance(value, dict) and "状态" in value:
            self.play_state.setText(f"{value['状态']} · {value['音频类型']}")
        self.extra_states[key] = value
        if key == "info":
            for label in ("设备名称", "固件版本"):
                self.info_labels[label].value.setText(str(value.get(label) or "—"))
            self.info_labels["机身颜色"].value.setText(str(value.get("颜色") or "—"))
        elif key == "codec":
            self.info_labels["音频编解码"].value.setText(str(value.get("编解码器") or "—"))
        elif key == "connection_mode":
            self.info_labels["连接模式"].value.setText(str(value.get("模式") or "—"))
        elif key == "bgm":
            self.probe_labels["BGM 模式"].value.setText(
                f"{value['onoff_text']} · {value['room_text']}")
        elif key == "head_gesture":
            self.probe_labels["头部手势"].value.setText(str(value.get("text") or "—"))
        elif key == "voice_assistant":
            self.probe_labels["语音助手"].value.setText(str(value.get("text") or "—"))
        elif key == "volume":
            slider = self.feature_controls["volume"]
            slider.blockSignals(True)
            slider.setValue(value)
            slider.blockSignals(False)
        elif key == "voice":
            self._building = True
            idx = self.voice_combo.findData(value["音量"])
            if idx >= 0:
                self.voice_combo.setCurrentIndex(idx)
            self.voice_combo.setEnabled(value.get("音量") is not None)
            self.info_labels["语音提示音量"].value.setText(
                str(value.get("音量标签") or value.get("音量") or "—"))
            self._building = False
        elif key == "upmix":
            self._building = True
            idx = self.upmix_combo.findData(value["模式代码"])
            if idx >= 0:
                self.upmix_combo.setCurrentIndex(idx)
            self._building = False
        elif key == "wearing_status":
            self.wearing_state.setText(value["状态"])
        elif key == "multipoint":
            self._render_multipoint(value)
        elif key == "poweroff":
            self._building = True
            idx = self.power_combo.findData(value["时段一代码"])
            if idx >= 0:
                self.power_combo.setCurrentIndex(idx)
            self._building = False
        elif key in self.feature_toggles:
            toggle = self.feature_toggles[key]
            toggle.blockSignals(True)
            toggle.setChecked(value["开启"])
            toggle.blockSignals(False)
        self.lbl_extra_state.setText("已读取耳机支持的设置")

    def _render_multipoint(self, value):
        while self.multi_list.count():
            item = self.multi_list.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        devices = value.get("设备") or []
        self.multi_state.setText(f"耳机记住 {len(devices)} 台设备")
        for dev in devices:
            self.multi_list.addWidget(DeviceRow(
                dev.get("名称") or "未命名设备",
                dev.get("mac") or "—",
                CODEC_NAMES.get(dev.get("codec"), "—"),
            ))

    def _play(self, action):
        if self.worker.client.connected:
            self.worker.submit("feature:playback", lambda: features.control_playback(self.worker.client, action))
            QTimer.singleShot(600, lambda: self.worker.submit("feature:playback", lambda: features.query_playback_status(self.worker.client)))

    def _set_feature(self, key, value):
        if not self.worker.client.connected or self._building:
            return
        def job():
            c = self.worker.client
            if key == "volume":
                features.set_volume(c, value)
                return features.query_volume(c)
            if key == "wearing":
                features.set_wearing_detection(c, bool(value))
                return features.query_wearing_detection(c)
            if key == "speak":
                current = self.extra_states.get("speak", {})
                features.set_speak_to_chat(c, bool(value), current.get("预览", False))
                return features.query_speak_to_chat(c)
            if key == "dsee":
                features.set_dsee(c, bool(value))
                return features.query_dsee(c)
            if key == "voice":
                return features.set_voice_guidance(c, volume=value)
            if key == "poweroff":
                current = self.extra_states.get("poweroff", {})
                features.set_auto_power_off(c, value, current.get("时段二代码", 0))
                return features.query_auto_power_off(c)
            if key == "upmix":
                return experimental.set_upmix_cinema_mode(c, value)
            raise ValueError(key)
        self.worker.submit(f"feature:{key}", job)

    def _update_product_art(self):
        """Use the colour returned by the headset, never assume black."""
        color = self.worker.client.model_color
        name = COLOURS.get(color, ("未知", "未知"))[0]
        filename = product_image(self.model, color)
        if filename:
            self.art.set_image(filename)
            self._last_image_color = color
            self._log("INFO", f"设备颜色代码 0x{color:02X} · {name}")
        self.info_labels["设备名称"].value.setText(self.model)
        if color is None:
            self.info_labels["机身颜色"].value.setText("耳机未返回颜色信息")
        else:
            self.info_labels["机身颜色"].value.setText(COLOURS.get(color, ("未知", "未知"))[1])

    def refresh_battery(self):
        if self.worker.client.connected:
            self.worker.submit("battery", self.worker.client.get_battery)

    def refresh_noise(self):
        if self.worker.client.connected:
            self.worker.submit("noise", self.worker.client.get_noise)

    def refresh_eq(self):
        if self.worker.client.connected:
            self.worker.submit("eq", self.worker.client.get_eq)

    def _poll(self):
        if self.worker.client.connected and not self._busy:
            self.refresh_battery()
        if self.worker.client.connected and self.worker.client.model_color != self._last_image_color:
            self._update_product_art()

    def _setup_model_ui(self):
        is_xm6 = "XM6" in self.model.upper()
        self.is_v1 = self.worker.client.protocol == "v1"
        self.chk_auto.setVisible(is_xm6)
        self._building = True
        self.combo_preset.clear()
        allowed = (0x00, 0x30, 0x31, 0x32, 0x33, 0xA0, 0xA1, 0xA2) if is_xm6 else (0x00, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0xA0, 0xA1, 0xA2)
        for code in allowed:
            self.combo_preset.addItem(PRESET_NAMES.get(code, f"0x{code:02X}"), code)
        if (not is_xm6 or self.is_v1) and len(self.eq_widget.sliders) != 6:
            parent_layout = self.eq_widget.parentWidget().layout()
            parent_layout.removeWidget(self.eq_widget)
            self.eq_widget.deleteLater()
            self.eq_widget = Equalizer(["BASS", "400", "1k", "2.5k", "6.3k", "16k"], 20, 10)
            parent_layout.insertWidget(2, self.eq_widget)
        self._building = False

    def _render_noise(self):
        self._control_loading = True
        st = self.noise
        self.btn_nc.setChecked(bool(st.total_on) and st.mode == 0 and not st.wind)
        self.btn_amb.setChecked(bool(st.total_on) and st.mode == 1 and not st.wind)
        self.btn_off.setChecked(not st.total_on)
        for toggle, checked in ((self.chk_voice, st.voice), (self.chk_auto, st.auto_ambient)):
            toggle.blockSignals(True)
            toggle.setChecked(bool(checked))
            toggle.blockSignals(False)
        self.slider_level.blockSignals(True)
        self.slider_level.setValue(max(1, min(20, st.level)))
        self.slider_level.blockSignals(False)
        self.lbl_level.setText(str(max(1, min(20, st.level))))
        self.lbl_noise_state.setText(f"当前状态  ·  {st.label}" + (f"  ·  环境音 {st.level}" if st.total_on and st.mode and not st.wind else ""))
        idx = self.sens_combo.findData(st.sensitivity)
        if idx >= 0:
            self.sens_combo.setCurrentIndex(idx)
        self._control_loading = False

    def _render_eq(self):
        self._building = True
        idx = self.combo_preset.findData(self.eq.preset)
        if idx >= 0:
            self.combo_preset.setCurrentIndex(idx)
        self._building = False
        self.eq_widget.set_values(self.eq.bands)

    def set_mode(self, mode):
        if not self.worker.client.connected:
            self.connect_device()
            return
        st = self.noise
        def job():
            self.worker.client.set_noise(mode=st.mode if mode < 0 else mode, level=max(1, self.slider_level.value()), voice=int(self.chk_voice.checked), auto_ambient=int(self.chk_auto.checked), sensitivity=st.sensitivity, on=int(mode >= 0), subtype=st.subtype)
            return True
        self.worker.submit("mode", job)

    def _apply_level(self):
        if self.worker.client.connected:
            st = self.noise
            self.worker.submit("level", lambda: self.worker.client.set_noise(mode=1, level=self.slider_level.value(), voice=int(self.chk_voice.checked), auto_ambient=int(self.chk_auto.checked), sensitivity=st.sensitivity, on=1, subtype=st.subtype))

    def _on_voice_toggled(self, checked):
        self._toggle_noise(voice=int(checked))

    def _on_auto_toggled(self, checked):
        self._toggle_noise(auto_ambient=int(checked))

    def _set_sensitivity(self, sensitivity):
        self._toggle_noise(sensitivity=sensitivity)

    def _toggle_noise(self, **kwargs):
        if self._control_loading or not self.worker.client.connected or not self.noise.total_on:
            return
        st = self.noise
        values = dict(mode=st.mode, level=st.level, voice=st.voice, auto_ambient=st.auto_ambient, sensitivity=st.sensitivity, on=1, subtype=st.subtype)
        values.update(kwargs)
        self.worker.submit("mode", lambda: self.worker.client.set_noise(**values))

    def _on_preset_changed(self, index):
        code = self.combo_preset.itemData(index)
        if not self._building and self.worker.client.connected and code is not None:
            self.worker.submit("preset", lambda: self.worker.client.set_eq_preset(int(code)))

    def _reset_eq(self):
        for slider in self.eq_widget.sliders:
            slider.setValue(self.eq_widget.offset)

    def apply_bands(self):
        if not self.worker.client.connected:
            return
        preset = self.combo_preset.currentData()
        if self.is_v1:
            # V1 has no custom slots: the preset field is always 0xFF.
            preset = 0xFF
        if preset not in (0xA0, 0xA1, 0xA2):
            preset = 0xA0
        values = self.eq_widget.get_values()
        self.worker.submit("bands", lambda: self.worker.client.set_eq_bands_smart(int(preset), values, current=self.eq))

    def closeEvent(self, event):
        self.timer.stop()
        self.worker.stop()
        super().closeEvent(event)


def main() -> int:
    import sys
    app = QApplication(sys.argv)
    apply_fonts(app)
    app.setApplicationName("Sound Connect")
    win = MainWindow()
    win.show()
    win._log("INFO", win._backdrop_status)
    return app.exec()
