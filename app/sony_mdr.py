"""Sony MDR/Tandem control over Bluetooth Classic RFCOMM (V1 and V2).

Reverse engineered from the official Sony Sound Connect APK
(com.sony.songpal.mdr) and cross-checked against the public
"sony-xm4-xm5-xm6-control" protocol notes.

Transport : RFCOMM, service UUID 956C7B26-... (V2) or 96CC203E-... (V1, XM4 and older)
Frame     : 3E | type | seq | len(4, BE) | payload | checksum | 3C   (escaped)

V1 and V2 share the framing and the seq/ACK rules; only the service UUID, the
handshake reply length and a few command payloads differ.  Everything V1 here
is taken from the protocol notes and Gadgetbridge test vectors: **no V1 device
has ever been connected to this code**, so treat V1 as unverified.
"""

from __future__ import annotations

import ctypes
import socket
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Iterable, Optional

AF_BTH = getattr(socket, "AF_BTH", 32)
BTHPROTO_RFCOMM = getattr(socket, "BTHPROTO_RFCOMM", 3)
SOL_RFCOMM = 3
SO_BTH_AUTHENTICATE = 0x80000001
SO_BTH_ENCRYPT = 0x00000002

SERVICE_V2 = "956C7B26-D49A-4BA8-B03F-B17D393CB6E2"
SERVICE_V1 = "96CC203E-5068-46AD-B32D-E316F5E069BA"

TYPE_ACK = 0x01
TYPE_DATA = 0x0C
TYPE_DATA2 = 0x0E

# V1 battery (XM4 and older): 10 00 -> 11/13 00 <level> <charging>
V1_BATTERY_QUERY = b"\x10\x00"
V1_BATTERY_REPLY = 0x11
V1_BATTERY_NOTIFY = 0x13
V1_NOISE_SUBTYPE = 0x02
V1_EQ_SUBTYPE = 0x01


class _SockaddrBth(ctypes.Structure):
    # The Windows SDK struct is byte-packed (sizeof == 30).
    _pack_ = 1
    _fields_ = [
        ("addressFamily", ctypes.c_ushort),
        ("btAddr", ctypes.c_ulonglong),
        ("serviceClassId", ctypes.c_ubyte * 16),
        ("port", ctypes.c_ulong),
    ]


def mac_to_int(mac: str) -> int:
    parts = mac.replace("-", ":").split(":")
    if len(parts) != 6:
        raise ValueError(f"invalid MAC address: {mac}")
    value = 0
    for part in parts:
        value = (value << 8) | int(part, 16)
    return value


def _guid_bytes(guid: str) -> bytes:
    buf = (ctypes.c_ubyte * 16)()
    rpc = ctypes.windll.rpcrt4
    if rpc.UuidFromStringA(guid.encode("ascii") + b"\x00", ctypes.byref(buf)) != 0:
        raise ValueError(f"invalid GUID: {guid}")
    return bytes(buf)


def _escape(data: bytes) -> bytes:
    out = bytearray()
    for b in data:
        if b == 0x3C:
            out += b"\x3d\x2c"
        elif b == 0x3D:
            out += b"\x3d\x2d"
        elif b == 0x3E:
            out += b"\x3d\x2e"
        else:
            out.append(b)
    return bytes(out)


def _unescape(data: bytes) -> Optional[bytes]:
    out = bytearray()
    i = 0
    while i < len(data):
        b = data[i]
        if b == 0x3D:
            if i + 1 >= len(data):
                return None
            nxt = data[i + 1]
            if nxt == 0x2C:
                out.append(0x3C)
            elif nxt == 0x2D:
                out.append(0x3D)
            elif nxt == 0x2E:
                out.append(0x3E)
            else:
                return None
            i += 2
        else:
            out.append(b)
            i += 1
    return bytes(out)


def build_frame(msg_type: int, seq: int, payload: bytes = b"") -> bytes:
    body = bytes([msg_type, seq]) + len(payload).to_bytes(4, "big") + payload
    checksum = sum(body) & 0xFF
    return b"\x3e" + _escape(body + bytes([checksum])) + b"\x3c"


def build_ack(seq: int) -> bytes:
    return build_frame(TYPE_ACK, seq, b"")


@dataclass
class BatteryState:
    level: Optional[int] = None
    charging: Optional[int] = None
    threshold: Optional[int] = None

    @property
    def charging_text(self) -> str:
        return {0: "未充电", 1: "充电中", 2: "未知", 3: "已充满"}.get(
            self.charging, "—"
        )


@dataclass
class NoiseState:
    subtype: int = 0x19
    total_on: int = 0
    mode: int = 0           # 0 = NC, 1 = ambient
    voice: int = 0          # focus on voice
    level: int = 20         # ambient level 1..20
    auto_ambient: int = 0   # XM6 (subtype 0x19)
    sensitivity: int = 0    # XM6: 0 standard / 1 high / 2 low
    v1: bool = False        # V1 reply carries an extra "setting type" byte
    setting_type: int = 0   # V1: 0x02 = wind-noise capable, 0x00 = not
    wind: int = 0           # V1 only: 1 = wind-noise reduction mode

    @property
    def label(self) -> str:
        if not self.total_on:
            return "关闭"
        if self.v1 and self.wind:
            return "风噪减低"
        return "降噪" if self.mode == 0 else "环境音"


@dataclass
class EqState:
    preset: int = 0
    bands: list[int] = field(default_factory=list)  # raw 0..255


EQ_PRESETS_XM6 = [
    (0x00, "关闭"),
    (0x30, "Heavy"),
    (0x31, "Clear"),
    (0x32, "Hard"),
    (0x33, "Soft"),
    (0xA0, "手动"),
    (0xA1, "自定义 1"),
    (0xA2, "自定义 2"),
]

EQ_PRESETS_V1 = [
    (0x00, "关闭"),
    (0x10, "Bright"),
    (0x11, "Excited"),
    (0x12, "Mellow"),
    (0x13, "Relaxed"),
    (0x14, "Vocal"),
    (0x15, "Treble Boost"),
    (0x16, "Bass Boost"),
    (0x17, "Speech"),
    (0xA0, "手动"),
    (0xA1, "自定义 1"),
    (0xA2, "自定义 2"),
]

NC_LABELS = {0: "降噪", 1: "环境音"}


class SonyMdrClient:
    def __init__(self, on_notify: Optional[Callable[[bytes], None]] = None):
        self.on_notify = on_notify
        self._sock: Optional[socket.socket] = None
        self._reader: Optional[threading.Thread] = None
        self._running = False
        self._send_lock = threading.Lock()
        self._lock = threading.RLock()
        self._cv = threading.Condition(self._lock)
        self._awaiting: Optional[set[int]] = None
        self._reply: Optional[bytes] = None
        self._ack: Optional[int] = None
        self.seq = 0
        self.connected = False
        self.device_name = ""
        self.protocol_reply = b""
        self.last_error = ""
        self._model = ""
        self.model_series: Optional[int] = None
        self.model_color: Optional[int] = None
        # "v1" / "v2", decided by the handshake reply length (4 vs 8 bytes).
        self.protocol = ""
        # XM6 answers EQ writes on inquired type 0x04 (PRESET_EQ_AND_ERRORCODE),
        # older models on 0x00 (PRESET_EQ). Both are accepted by XM6.
        self.eq_subtype = 0x00

    # ------------------------------------------------------------------ connect
    def connect(self, address: str, timeout: float = 8.0) -> None:
        """Connect over V2, falling back to the V1 service (XM4 and older)."""
        self.close()
        # An XM4 only advertises the V1 service, so V2 fails with WSA 10108 and
        # we try the other one.  The handshake decides which protocol we speak.
        last: Optional[Exception] = None
        for service in (SERVICE_V2, SERVICE_V1):
            try:
                self._connect_service(address, service, timeout)
            except ConnectionError as exc:
                last = exc
                continue
            try:
                time.sleep(0.5)  # Sony devices need a short settle time
                self._init_handshake()
            except Exception as exc:
                self.close()
                last = exc
                continue
            self.device_name = self._query_model_name() or self.device_name
            self._query_series_and_color()
            return
        self.close()
        raise last or ConnectionError("蓝牙连接失败")

    def _connect_service(self, address: str, service: str, timeout: float) -> None:
        self.close()
        sock = socket.socket(AF_BTH, socket.SOCK_STREAM, BTHPROTO_RFCOMM)
        one = ctypes.c_ulong(1)
        ws2 = ctypes.windll.ws2_32
        for opt in (SO_BTH_AUTHENTICATE, SO_BTH_ENCRYPT):
            ws2.setsockopt(sock.fileno(), SOL_RFCOMM, opt, ctypes.byref(one), 4)

        addr = _SockaddrBth()
        addr.addressFamily = AF_BTH
        addr.btAddr = mac_to_int(address)
        ctypes.memmove(
            ctypes.byref(addr.serviceClassId), _guid_bytes(service), 16
        )
        addr.port = 0

        # connect() has no timeout; run it in a helper thread.
        result: dict[str, object] = {}

        def _do_connect() -> None:
            try:
                result["ret"] = ws2.connect(
                    sock.fileno(), ctypes.byref(addr), ctypes.sizeof(addr)
                )
                result["err"] = ws2.WSAGetLastError()
            except Exception as exc:  # pragma: no cover
                result["exc"] = exc

        th = threading.Thread(target=_do_connect, daemon=True)
        th.start()
        th.join(timeout)
        if th.is_alive():
            sock.close()
            raise TimeoutError("蓝牙连接超时")
        if "exc" in result:
            sock.close()
            raise RuntimeError(f"蓝牙连接异常: {result['exc']}")
        if result.get("ret") != 0:
            err = result.get("err")
            sock.close()
            hints = {
                10049: "服务不可用：耳机可能未连接/未配对，或正在被手机占用",
                10061: "耳机拒绝连接",
                10108: f"找不到 Sony 控制服务 ({service[:8]})",
            }
            raise ConnectionError(hints.get(err, f"蓝牙连接失败 (WSA {err})"))

        sock.settimeout(0.5)
        self._sock = sock
        self._running = True
        self.connected = True
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()

    def _init_handshake(self) -> None:
        last_exc: Optional[Exception] = None
        for _ in range(3):
            try:
                reply = self.command(b"\x00\x00", {0x01}, timeout=2.0)
                self.protocol_reply = reply
                if len(reply) >= 8:
                    self.protocol = "v2"
                    return
                if len(reply) >= 4:
                    # V1 replies with 4 bytes; accept it so XM4 can proceed.
                    self.protocol = "v1"
                    return
            except Exception as exc:
                last_exc = exc
            time.sleep(1.0)
        raise ConnectionError(f"Tandem 初始化失败: {last_exc}")

    def _query_model_name(self) -> str:
        try:
            reply = self.command(b"\x04\x01", {0x05}, timeout=2.0)
            if len(reply) >= 4:
                length = reply[2]
                name = reply[3 : 3 + length].decode("utf-8", "replace")
                self._model = name
                return name
        except Exception:
            pass
        return ""

    def _query_series_and_color(self) -> None:
        """Read Sony DeviceInfo SERIES_AND_COLOR_INFO (Table 1, V2)."""
        if len(self.protocol_reply) < 8:
            return
        try:
            reply = self.command(b"\x04\x03", {0x05}, timeout=1.5)
            if len(reply) >= 4 and reply[1] == 0x03:
                self.model_series = reply[2]
                self.model_color = reply[3]
        except TimeoutError:
            pass

    def close(self) -> None:
        self._running = False
        self.connected = False
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        self._reader = None

    # ------------------------------------------------------------------- reader
    def _read_loop(self) -> None:
        buf = b""
        while self._running:
            sock = self._sock
            if sock is None:
                break
            try:
                chunk = sock.recv(4096)
            except socket.timeout:
                continue
            except OSError as exc:
                self.last_error = str(exc)
                break
            if not chunk:
                break
            buf += chunk
            while True:
                start = buf.find(b"\x3e")
                if start < 0:
                    buf = b""
                    break
                end = buf.find(b"\x3c", start + 1)
                if end < 0:
                    buf = buf[start:]
                    break
                raw = buf[start + 1 : end]
                buf = buf[end + 1 :]
                self._handle_raw(raw)
        self.connected = False
        with self._cv:
            self._cv.notify_all()

    def _handle_raw(self, raw: bytes) -> None:
        body = _unescape(raw)
        if body is None or len(body) < 7:
            return
        msg_type, seq = body[0], body[1]
        length = int.from_bytes(body[2:6], "big")
        if len(body) != 6 + length + 1:
            return
        if (sum(body[:-1]) & 0xFF) != body[-1]:
            return
        payload = body[6 : 6 + length]

        if msg_type == TYPE_ACK:
            with self._cv:
                if self._awaiting is not None:
                    self._ack = seq
                self._cv.notify_all()
            return

        # The headset always expects an ACK for data frames.
        try:
            self._write(build_ack(1 - seq))
        except OSError:
            return

        if not payload:
            return
        cmd = payload[0]
        with self._cv:
            if self._awaiting is not None and cmd in self._awaiting:
                self._reply = payload
                self._cv.notify_all()
                return
        if self.on_notify is not None:
            try:
                self.on_notify(payload)
            except Exception:
                pass

    # -------------------------------------------------------------------- write
    def _write(self, frame: bytes) -> None:
        sock = self._sock
        if sock is None:
            raise ConnectionError("未连接")
        with self._send_lock:
            sock.sendall(frame)

    def command(
        self,
        payload: bytes,
        reply_cmds: Iterable[int],
        timeout: float = 2.0,
        msg_type: int = TYPE_DATA,
    ) -> bytes:
        """Send one Tandem frame and wait for a reply by payload first byte.

        ``msg_type`` defaults to Table 1 (0x0C); Table 2 messages use 0x0E.
        Replies are matched only on ``payload[0]`` so both tables share the
        same wait path.
        """
        with self._lock:
            if not self.connected:
                raise ConnectionError("未连接")
            sent_seq = self.seq
            self._awaiting = set(reply_cmds)
            self._reply = None
            self._ack = None
            self._write(build_frame(msg_type, sent_seq, payload))
            deadline = time.monotonic() + timeout
            with self._cv:
                while self._reply is None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        self._awaiting = None
                        # The headset may have ACKed a frame it cannot answer
                        # (unsupported inquired type).  Advance to its ACK seq
                        # so the next command is not treated as a duplicate.
                        if self._ack is not None:
                            self.seq = self._ack
                        raise TimeoutError(
                            f"等待 0x{payload[0]:02X} 回复超时"
                        )
                    self._cv.wait(remaining)
                reply = self._reply
                self._reply = None
                self._awaiting = None
            self.seq = self._ack if self._ack is not None else 1 - sent_seq
            return reply

    def command2(
        self, payload: bytes, reply_cmds: Iterable[int], timeout: float = 2.0
    ) -> bytes:
        """Table 2 variant of :meth:`command` (frame type 0x0E)."""
        return self.command(payload, reply_cmds, timeout=timeout, msg_type=TYPE_DATA2)

    # ----------------------------------------------------------------- commands
    def get_battery(self) -> BatteryState:
        if self.protocol == "v1":
            reply = self.command(V1_BATTERY_QUERY, {V1_BATTERY_REPLY}, timeout=1.5)
            state = BatteryState()
            if len(reply) >= 4:
                state.level = reply[2]
                state.charging = reply[3]
            return state
        for query, reply_cmd in ((b"\x22\x00", 0x23), (b"\x22\x08", 0x23)):
            try:
                reply = self.command(query, {reply_cmd}, timeout=1.5)
            except TimeoutError:
                continue
            state = BatteryState()
            if len(reply) >= 4:
                state.level = reply[2]
                state.charging = reply[3]
                if query[1] == 0x08 and len(reply) >= 5:
                    state.threshold = reply[4]
                return state
        raise TimeoutError("电量查询无回复")

    def get_noise(self) -> NoiseState:
        if self.protocol == "v1":
            reply = self.command(
                bytes([0x66, V1_NOISE_SUBTYPE]), {0x67}, timeout=1.5
            )
            return parse_noise(reply)
        last: Optional[Exception] = None
        for subtype in (0x19, 0x17, 0x15):
            try:
                reply = self.command(bytes([0x66, subtype]), {0x67}, timeout=1.5)
            except TimeoutError as exc:
                last = exc
                continue
            return parse_noise(reply)
        raise TimeoutError(f"降噪状态查询无回复: {last}")

    def set_noise(
        self,
        *,
        mode: int,
        level: int,
        voice: int = 0,
        auto_ambient: int = 0,
        sensitivity: int = 0,
        on: int = 1,
        subtype: int = 0x19,
        wind: int = 0,
        setting_type: int = 0x02,
    ) -> None:
        level = max(1, min(20, int(level)))
        if self.protocol == "v1":
            # V1 layout: 68 02 <00 off | 11 on> <setting type> <mode>
            #            01 <voice> <level>.  Mode: 0 ambient, 1 wind, 2 NC.
            v1_mode = 1 if wind else (2 if mode == 0 else 0)
            payload = bytes([
                0x68,
                V1_NOISE_SUBTYPE,
                0x11 if on else 0x00,
                setting_type & 0xFF,
                v1_mode,
                0x01,
                voice & 1,
                level,
            ])
            self.command(payload, {0x67, 0x69}, timeout=2.0)
            return
        if subtype == 0x19:
            payload = bytes(
                [
                    0x68,
                    0x19,
                    0x01,
                    on & 1,
                    mode & 1,
                    voice & 1,
                    level,
                    auto_ambient & 1,
                    sensitivity & 0xFF,
                ]
            )
        else:
            payload = bytes(
                [0x68, subtype, 0x01, on & 1, mode & 1, voice & 1, level]
            )
        self.command(payload, {0x67, 0x69}, timeout=2.0)

    def get_eq(self) -> EqState:
        if self.protocol == "v1":
            reply = self.command(
                bytes([0x56, V1_EQ_SUBTYPE]), {0x57}, timeout=1.5
            )
            return parse_eq(reply)
        reply = self.command(b"\x56\x00", {0x57}, timeout=1.5)
        return parse_eq(reply)

    def set_eq_preset(self, preset: int) -> None:
        if self.protocol == "v1":
            self.command(
                bytes([0x58, V1_EQ_SUBTYPE, preset & 0xFF, 0x00]),
                {0x57, 0x59},
                timeout=2.0,
            )
            return
        self.command(
            bytes([0x58, self.eq_subtype, preset & 0xFF, 0x00]),
            {0x57, 0x59},
            timeout=2.0,
        )

    def set_eq_bands(self, preset: int, bands: Iterable[int]) -> None:
        values = [max(0, min(255, int(v))) for v in bands]
        if self.protocol == "v1":
            # V1 has no Custom 1/2: the preset field is always 0xFF.
            payload = bytes(
                [0x58, V1_EQ_SUBTYPE, 0xFF, len(values) & 0xFF]
            ) + bytes(values)
            try:
                self.command(payload, {0x57, 0x59}, timeout=2.0)
            except TimeoutError:
                current = self.get_eq()
                if list(current.bands) != values:
                    raise
            return
        payload = bytes(
            [0x58, self.eq_subtype, preset & 0xFF, len(values) & 0xFF]
        ) + bytes(values)
        # The headset silently drops a write whose values are identical to the
        # current ones, so a timeout here is not necessarily a failure.
        try:
            self.command(payload, {0x57, 0x59}, timeout=2.0)
        except TimeoutError:
            current = self.get_eq()
            if current.preset != (preset & 0xFF) or list(current.bands) != values:
                raise

    def set_eq_bands_smart(
        self, preset: int, bands: Iterable[int], current: Optional[EqState] = None
    ) -> str:
        """Write EQ bands, working around the XM6 echo-suppression quirk.

        XM6 ignores a band write whose payload equals the active values, and it
        also refuses explicit custom writes while a factory preset is active.
        Returns a short status string for the UI log.
        """
        values = [max(0, min(255, int(v))) for v in bands]
        cur = current if current is not None else self.get_eq()
        target = preset & 0xFF

        # 1. Switch to an editable (custom) slot first when needed.
        if cur.preset != target or cur.preset < 0xA0:
            if target < 0xA0:
                target = 0xA0
            try:
                self.set_eq_preset(target)
                time.sleep(0.15)
                cur = self.get_eq()
            except TimeoutError:
                pass

        # 2. Write the bands.
        self.set_eq_bands(target, values)
        time.sleep(0.15)
        after = self.get_eq()
        if list(after.bands) == values:
            return f"已写入 {target:#04x}（{len(values)} 段）"
        if after.bands == cur.bands and values != cur.bands:
            # Headset dropped it: retry once with a one-step offset trick.
            bumped = [min(255, v + 1) if v < 12 else max(0, v - 1) for v in values]
            self.set_eq_bands(target, bumped)
            time.sleep(0.15)
            self.set_eq_bands(target, values)
            time.sleep(0.15)
            after = self.get_eq()
            if list(after.bands) == values:
                return f"已写入 {target:#04x}（{len(values)} 段，二次尝试）"
        return f"耳机未接受这些频段值（当前 {after.bands}）"


def parse_noise(reply: bytes) -> NoiseState:
    st = NoiseState()
    if len(reply) >= 2:
        st.subtype = reply[1]
    if len(reply) >= 8 and reply[1] == V1_NOISE_SUBTYPE:
        # V1: 67 02 <on: 00|11> <setting type> <mode> <?> <voice> <level>
        st.v1 = True
        st.total_on = 1 if reply[2] == 0x11 else 0
        st.setting_type = reply[3]
        v1_mode = reply[4]
        st.mode = 0 if v1_mode == 2 else 1
        st.wind = 1 if v1_mode == 1 else 0
        st.voice = reply[6]
        st.level = reply[7]
        return st
    if len(reply) >= 7:
        st.total_on = reply[3]
        st.mode = reply[4]
        st.voice = reply[5]
        st.level = reply[6]
    if len(reply) >= 9:
        st.auto_ambient = reply[7]
        st.sensitivity = reply[8]
    return st


def parse_eq(reply: bytes) -> EqState:
    st = EqState()
    if len(reply) >= 4:
        st.preset = reply[2]
        count = reply[3]
        st.bands = list(reply[4 : 4 + count])
    return st


def parse_battery_notify(payload: bytes) -> Optional[BatteryState]:
    if len(payload) >= 4 and payload[0] in (V1_BATTERY_REPLY, V1_BATTERY_NOTIFY):
        return BatteryState(level=payload[2], charging=payload[3])
    if len(payload) >= 4 and payload[0] in (0x23, 0x25):
        st = BatteryState(level=payload[2], charging=payload[3])
        if payload[1] == 0x08 and len(payload) >= 5:
            st.threshold = payload[4]
        return st
    return None
