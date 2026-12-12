"""Verified Sony Tandem v2 feature helpers.

This module only uses the public ``SonyMdrClient.command`` API.  It does not
change ``sony_mdr.py`` or ``ui.py`` and it never sends a write from import
time or from a ``query_*`` function.

Payload sources are the official Sound Connect APK (jadx output) under
``com.sony.songpal.tandemfamily.message.mdr.p105v2``.  Every function names
the exact bytes it sends so unsupported models fail loudly instead of silently
pretending to work.
"""

from __future__ import annotations

import time
from typing import Any, Optional

from .sony_mdr import SonyMdrClient


class FeatureError(RuntimeError):
    """The headset answered, but the answer was not usable."""


class UnsupportedFeatureError(FeatureError):
    """The feature is not implemented for this transport/protocol/model."""


# Table 1 command bytes (Command.java, p105v2.table1).
CMD_GET_DEVICE_INFO = 0x04
CMD_RET_DEVICE_INFO = 0x05
CMD_COMMON_GET_STATUS = 0x14
CMD_COMMON_RET_STATUS = 0x15
CMD_POWER_GET_PARAM = 0x26
CMD_POWER_RET_PARAM = 0x27
CMD_POWER_SET_PARAM = 0x28
CMD_POWER_NTFY_PARAM = 0x29
CMD_AUDIO_GET_PARAM = 0xE6
CMD_AUDIO_RET_PARAM = 0xE7
CMD_AUDIO_SET_PARAM = 0xE8
CMD_AUDIO_NTFY_PARAM = 0xE9
CMD_PLAY_GET_STATUS = 0xA2
CMD_PLAY_RET_STATUS = 0xA3
CMD_PLAY_SET_STATUS = 0xA4
CMD_PLAY_NTFY_STATUS = 0xA5
CMD_PLAY_GET_PARAM = 0xA6
CMD_PLAY_RET_PARAM = 0xA7
CMD_PLAY_SET_PARAM = 0xA8
CMD_PLAY_NTFY_PARAM = 0xA9
CMD_SYSTEM_GET_PARAM = 0xF6
CMD_SYSTEM_RET_PARAM = 0xF7
CMD_SYSTEM_SET_PARAM = 0xF8
CMD_SYSTEM_NTFY_PARAM = 0xF9


# OnOffSettingValue: ON=0, OFF=1 (inverted vs. NcAsmOnOffValue).
ONOFF_ON = 0x00
ONOFF_OFF = 0x01


COLOR_NAMES = {
    0x00: "默认（按黑色显示）",
    0x01: "黑色",
    0x02: "白色",
    0x03: "银色",
    0x04: "红色",
    0x05: "蓝色",
    0x06: "粉色",
    0x07: "黄色",
    0x08: "绿色",
    0x09: "灰色",
    0x0A: "金色",
    0x0B: "奶油色",
    0x0C: "橙色",
    0x0D: "棕色（米色）",
    0x0E: "紫色",
}

SERIES_NAMES = {
    0x00: "无系列",
    0x02: "EXTRA BASS",
    0x03: "ULT POWER SOUND",
    0x20: "h.ear",
    0x30: "PREMIUM",
    0x40: "运动",
    0x50: "休闲",
    0x60: "LinkBuds",
    0x70: "颈挂",
    0x80: "LinkPod",
    0x90: "游戏",
}

PLAYBACK_STATUS = {
    0x00: "未确定",
    0x01: "播放中",
    0x02: "已暂停",
    0x03: "已停止",
}

MUSIC_CALL_STATUS = {0x00: "音乐", 0x01: "通话"}

PLAYBACK_ACTIONS = {
    "播放": 0x07,
    "暂停": 0x01,
    "下一曲": 0x02,
    "上一曲": 0x03,
    "停止": 0x06,
    "快进": 0x08,
    "快退": 0x09,
}

AUTO_POWER_MODES = {
    0x00: "5 分钟",
    0x01: "30 分钟",
    0x02: "60 分钟",
    0x03: "180 分钟",
    0x04: "15 分钟",
    0x05: "关闭",
    # AutoPowerOffWearingDetectionElements.java:6-13.
    0x10: "取下耳机后关闭",
    0x11: "关闭",
}

CODEC_NAMES = {
    0x00: "未确定",
    0x01: "SBC",
    0x02: "AAC",
    0x03: "LDAC",
    0x20: "aptX",
    0x21: "aptX HD",
    0x30: "LC3",
}

CONNECTION_MODES = {
    0x00: "音质优先",
    0x01: "连接优先",
    0x02: "低延迟（Beta）",
}

# Table 2 command bytes (p105v2.table2.Command); frames use type 0x0E.
CMD_VOICE_GET_STATUS = 0x42
CMD_VOICE_RET_STATUS = 0x43
CMD_VOICE_SET_STATUS = 0x44
CMD_VOICE_NTFY_STATUS = 0x45
CMD_VOICE_GET_PARAM = 0x46
CMD_VOICE_RET_PARAM = 0x47
CMD_VOICE_SET_PARAM = 0x48
CMD_VOICE_NTFY_PARAM = 0x49

# VoiceGuidanceInquiredType (p105v2.table2.voiceguidance.param).
VOICE_INQUIRED_LANGUAGE_SWITCH = 0x02
VOICE_INQUIRED_ONOFF_ONLY = 0x03
VOICE_INQUIRED_VOLUME = 0x20
VOICE_INQUIRED_VOLUME_5STEP = 0x21

# VoiceGuidanceStatusType.
VOICE_STATUS_ON_OFF = 0x00
VOICE_STATUS_LANGUAGE = 0x01

VOICE_LANGUAGES = {
    0x00: "未定义",
    0x01: "英语",
    0x02: "法语",
    0x03: "德语",
    0x04: "西班牙语",
    0x05: "意大利语",
    0x06: "葡萄牙语",
    0x07: "荷兰语",
    0x08: "瑞典语",
    0x09: "芬兰语",
    0x0A: "俄语",
    0x0B: "日语",
    0x0C: "巴西葡萄牙语",
    0x0D: "韩语",
    0x0E: "土耳其语",
    0xF0: "中文",
}

VOICE_LANGUAGE_ALIASES = {
    "未定义": 0x00,
    "undefined": 0x00,
    "英语": 0x01,
    "english": 0x01,
    "en": 0x01,
    "法语": 0x02,
    "french": 0x02,
    "fr": 0x02,
    "德语": 0x03,
    "german": 0x03,
    "de": 0x03,
    "西班牙语": 0x04,
    "spanish": 0x04,
    "es": 0x04,
    "意大利语": 0x05,
    "italian": 0x05,
    "it": 0x05,
    "葡萄牙语": 0x06,
    "portuguese": 0x06,
    "pt": 0x06,
    "荷兰语": 0x07,
    "dutch": 0x07,
    "nl": 0x07,
    "瑞典语": 0x08,
    "swedish": 0x08,
    "sv": 0x08,
    "芬兰语": 0x09,
    "finnish": 0x09,
    "fi": 0x09,
    "俄语": 0x0A,
    "russian": 0x0A,
    "ru": 0x0A,
    "日语": 0x0B,
    "japanese": 0x0B,
    "ja": 0x0B,
    "巴西葡萄牙语": 0x0C,
    "brazilian portuguese": 0x0C,
    "pt-br": 0x0C,
    "韩语": 0x0D,
    "korean": 0x0D,
    "ko": 0x0D,
    "土耳其语": 0x0E,
    "turkish": 0x0E,
    "tr": 0x0E,
    "中文": 0xF0,
    "chinese": 0xF0,
    "zh": 0xF0,
}

VOICE_VOLUME_LABELS = {
    -2: "最小（-2）",
    -1: "较小（-1）",
    0: "标准（0）",
    1: "较大（1）",
    2: "最大（2）",
}


def _require_v2(client: SonyMdrClient, feature: str) -> None:
    reply = getattr(client, "protocol_reply", b"") or b""
    if len(reply) < 8:
        raise UnsupportedFeatureError(
            f"{feature} 需要 Tandem v2（8 字节初始化回复）；当前是 V1/未握手设备"
        )


def _command(
    client: SonyMdrClient,
    payload: bytes,
    reply_cmds: set[int],
    *,
    feature: str,
    timeout: float = 2.0,
    msg_type: Optional[int] = None,
) -> bytes:
    try:
        kwargs = {"timeout": timeout}
        if msg_type is not None:
            kwargs["msg_type"] = msg_type
        reply = client.command(payload, reply_cmds, **kwargs)
    except TimeoutError as exc:
        raise FeatureError(
            f"{feature} 超时：耳机未响应 {payload.hex(' ').upper()}；"
            "该型号可能不支持，或正在被手机占用"
        ) from exc
    except Exception as exc:
        raise FeatureError(f"{feature} 失败：{type(exc).__name__}: {exc}") from exc
    return bytes(reply)


def _require_len(reply: bytes, minimum: int, feature: str) -> None:
    if len(reply) < minimum:
        raise FeatureError(
            f"{feature} 回复过短：{reply.hex(' ').upper()}（需要至少 {minimum} 字节）"
        )


def _string_at(reply: bytes, offset: int, feature: str) -> str:
    _require_len(reply, offset + 1, feature)
    length = reply[offset]
    _require_len(reply, offset + 1 + length, feature)
    return reply[offset + 1 : offset + 1 + length].decode("utf-8", "replace")


def _bool_from_onoff(value: int) -> bool:
    if value not in (ONOFF_ON, ONOFF_OFF):
        raise FeatureError(f"开关值非法：0x{value:02X}（应为 0x00 开 / 0x01 关）")
    return value == ONOFF_ON


def _onoff_from_bool(value: bool) -> int:
    return ONOFF_ON if value else ONOFF_OFF


# ---------------------------------------------------------------- device info
def parse_device_info(
    model_reply: Optional[bytes] = None,
    fw_reply: Optional[bytes] = None,
    color_reply: Optional[bytes] = None,
) -> dict[str, Any]:
    """Parse 05 01/02/03 replies without touching the socket."""
    info: dict[str, Any] = {
        "设备名称": None,
        "固件版本": None,
        "系列代码": None,
        "系列": None,
        "颜色代码": None,
        "颜色": None,
        "序列号": None,
        "序列号说明": "V2 设备信息不提供序列号",
    }
    if model_reply:
        if len(model_reply) < 3 or model_reply[0] != CMD_RET_DEVICE_INFO or model_reply[1] != 0x01:
            raise FeatureError(f"设备名称回复格式错误：{model_reply.hex(' ').upper()}")
        info["设备名称"] = _string_at(model_reply, 2, "设备名称")
    if fw_reply:
        if len(fw_reply) < 3 or fw_reply[0] != CMD_RET_DEVICE_INFO or fw_reply[1] != 0x02:
            raise FeatureError(f"固件版本回复格式错误：{fw_reply.hex(' ').upper()}")
        info["固件版本"] = _string_at(fw_reply, 2, "固件版本")
    if color_reply:
        if len(color_reply) < 4 or color_reply[0] != CMD_RET_DEVICE_INFO or color_reply[1] != 0x03:
            raise FeatureError(f"颜色回复格式错误：{color_reply.hex(' ').upper()}")
        series, color = color_reply[2], color_reply[3]
        info["系列代码"] = series
        info["系列"] = SERIES_NAMES.get(series, f"未知系列 0x{series:02X}")
        info["颜色代码"] = color
        info["颜色"] = COLOR_NAMES.get(color, f"未知颜色 0x{color:02X}")
    return info


def query_device_info(client: SonyMdrClient) -> dict[str, Any]:
    """Read model name, firmware, series and colour.

    Sends, in order (each is read-only):
      model: 04 01 -> 05 01 <len> <UTF-8>
      fw:    04 02 -> 05 02 <len> <UTF-8>
      color: 04 03 -> 05 03 <series> <color>
    """
    _require_v2(client, "设备信息")
    model = _command(client, b"\x04\x01", {CMD_RET_DEVICE_INFO}, feature="设备名称")
    fw: Optional[bytes] = None
    try:
        fw = _command(client, b"\x04\x02", {CMD_RET_DEVICE_INFO}, feature="固件版本")
    except FeatureError:
        fw = None
    color: Optional[bytes] = None
    try:
        color = _command(client, b"\x04\x03", {CMD_RET_DEVICE_INFO}, feature="设备颜色")
    except FeatureError:
        color = None
    return parse_device_info(model, fw, color)


def query_serial_number(client: SonyMdrClient) -> str:
    """V2 has no serial-number query; fail instead of returning the MAC."""
    raise UnsupportedFeatureError(
        "V2 设备信息只有 0x04 01/02/03/04（名称/固件/系列颜色/说明书），"
        "没有序列号；序列号仅存在于 V1 固件升级的 UpdtRetParamSerialNumber。"
    )


# ------------------------------------------------------------------- playback
def parse_playback_status(reply: bytes) -> dict[str, Any]:
    if len(reply) < 5 or reply[0] != CMD_PLAY_RET_STATUS or reply[1] != 0x01:
        raise FeatureError(f"播放状态回复格式错误：{reply.hex(' ').upper()}")
    enabled = reply[2] == 0x00  # EnableDisable: ENABLE=0
    status = reply[3]
    music_call = reply[4]
    return {
        "可用": enabled,
        "状态代码": status,
        "状态": PLAYBACK_STATUS.get(status, f"未知 0x{status:02X}"),
        "音频类型": MUSIC_CALL_STATUS.get(music_call, f"未知 0x{music_call:02X}"),
    }


def query_playback_status(client: SonyMdrClient) -> dict[str, Any]:
    """A2 01 -> A3 01 <enable> <playbackStatus> <musicCallStatus>."""
    _require_v2(client, "播放状态")
    reply = _command(
        client, b"\xA2\x01", {CMD_PLAY_RET_STATUS}, feature="播放状态"
    )
    return parse_playback_status(reply)


def parse_volume(reply: bytes, subtype: int = 0x20) -> int:
    if len(reply) < 3 or reply[0] != CMD_PLAY_RET_PARAM or reply[1] != subtype:
        raise FeatureError(f"音量回复格式错误：{reply.hex(' ').upper()}")
    return reply[2]


def query_volume(client: SonyMdrClient) -> int:
    """A6 20 -> A7 20 <0..255>."""
    _require_v2(client, "音量")
    return parse_volume(
        _command(client, b"\xA6\x20", {CMD_PLAY_RET_PARAM}, feature="音量")
    )


def set_volume(client: SonyMdrClient, volume: int) -> None:
    """A8 20 <0..255>; write only, headset replies by A7/ACK."""
    _require_v2(client, "音量")
    if not 0 <= int(volume) <= 255:
        raise ValueError("音量必须是 0..255")
    _command(
        client,
        bytes([CMD_PLAY_SET_PARAM, 0x20, int(volume)]),
        {CMD_PLAY_RET_PARAM, CMD_PLAY_NTFY_PARAM},
        feature="设置音量",
    )


def control_playback(client: SonyMdrClient, action: str) -> None:
    """A4 01 00 <action>; EnableDisable.ENABLE is 0x00, not 0x01."""
    _require_v2(client, "播放控制")
    if action not in PLAYBACK_ACTIONS:
        raise ValueError(f"未知播放动作：{action}；可用：{', '.join(PLAYBACK_ACTIONS)}")
    _command(
        client,
        bytes([CMD_PLAY_SET_STATUS, 0x01, 0x00, PLAYBACK_ACTIONS[action]]),
        {CMD_PLAY_RET_STATUS, CMD_PLAY_NTFY_STATUS},
        feature=f"播放控制（{action}）",
    )


def toggle_play_pause(client: SonyMdrClient) -> str:
    """Read status, then send the opposite action. Returns the action sent."""
    state = query_playback_status(client)
    action = "暂停" if state["状态"] == "播放中" else "播放"
    control_playback(client, action)
    return action


# ------------------------------------------------------------- wearing / talk
def parse_wearing_detection(reply: bytes) -> bool:
    if len(reply) < 3 or reply[0] != CMD_SYSTEM_RET_PARAM or reply[1] != 0x01:
        raise FeatureError(f"佩戴检测回复格式错误：{reply.hex(' ').upper()}")
    return _bool_from_onoff(reply[2])


def query_wearing_detection(client: SonyMdrClient) -> dict[str, Any]:
    """F6 01 -> F7 01 <00 开 / 01 关>.

    This is the "摘戴自动播放/暂停" setting, not a live worn/not-worn sensor
    value.  V2 has no live wearing-state query on the RFCOMM control channel.
    """
    _require_v2(client, "佩戴检测")
    enabled = parse_wearing_detection(
        _command(client, b"\xF6\x01", {CMD_SYSTEM_RET_PARAM}, feature="佩戴检测")
    )
    return {
        "开启": enabled,
        "说明": "摘戴自动播放/暂停；V2 不提供实时佩戴状态",
    }


def set_wearing_detection(client: SonyMdrClient, enabled: bool) -> None:
    """F8 01 <00 开 / 01 关>."""
    _require_v2(client, "佩戴检测")
    try:
        _command(client, bytes([CMD_SYSTEM_SET_PARAM, 0x01, _onoff_from_bool(enabled)]), {CMD_SYSTEM_RET_PARAM}, feature="设置佩戴检测")
    except FeatureError:
        state = query_wearing_detection(client)
        if state["开启"] != enabled:
            raise


def parse_speak_to_chat(reply: bytes) -> dict[str, Any]:
    if len(reply) < 4 or reply[0] != CMD_SYSTEM_RET_PARAM or reply[1] != 0x02:
        raise FeatureError(f"Speak-to-Chat 回复格式错误：{reply.hex(' ').upper()}")
    return {
        "开启": _bool_from_onoff(reply[2]),
        "预览": _bool_from_onoff(reply[3]),
    }


def query_speak_to_chat(client: SonyMdrClient) -> dict[str, Any]:
    """F6 02 -> F7 02 <on> <preview> (SMART_TALKING_MODE_TYPE1)."""
    _require_v2(client, "Speak-to-Chat")
    return parse_speak_to_chat(
        _command(client, b"\xF6\x02", {CMD_SYSTEM_RET_PARAM}, feature="Speak-to-Chat")
    )


def set_speak_to_chat(
    client: SonyMdrClient, enabled: bool, preview: bool = False
) -> None:
    """F8 02 <on> <preview>."""
    _require_v2(client, "Speak-to-Chat")
    _command(
        client,
        bytes(
            [
                CMD_SYSTEM_SET_PARAM,
                0x02,
                _onoff_from_bool(enabled),
                _onoff_from_bool(preview),
            ]
        ),
        {CMD_SYSTEM_RET_PARAM, CMD_SYSTEM_NTFY_PARAM},
        feature="设置 Speak-to-Chat",
    )


# ----------------------------------------------------------------------- DSEE
def parse_dsee(reply: bytes) -> dict[str, Any]:
    if len(reply) < 3 or reply[0] != CMD_AUDIO_RET_PARAM or reply[1] != 0x01:
        raise FeatureError(f"DSEE 回复格式错误：{reply.hex(' ').upper()}")
    value = reply[2]
    if value not in (0x00, 0x01):
        raise FeatureError(f"DSEE 值非法：0x{value:02X}")
    return {"开启": value == 0x01, "模式": "自动" if value == 0x01 else "关闭"}


def query_dsee(client: SonyMdrClient) -> dict[str, Any]:
    """E6 01 -> E7 01 <00 关 / 01 自动> (AudioInquiredType.UPSCALING)."""
    _require_v2(client, "DSEE")
    return parse_dsee(
        _command(client, b"\xE6\x01", {CMD_AUDIO_RET_PARAM}, feature="DSEE")
    )


def set_dsee(client: SonyMdrClient, enabled: bool) -> None:
    """E8 01 <00 关 / 01 自动>."""
    _require_v2(client, "DSEE")
    _command(
        client,
        bytes([CMD_AUDIO_SET_PARAM, 0x01, 0x01 if enabled else 0x00]),
        {CMD_AUDIO_RET_PARAM, CMD_AUDIO_NTFY_PARAM},
        feature="设置 DSEE",
    )


# ------------------------------------------------------------ auto power off
def parse_auto_power_off(reply: bytes) -> dict[str, Any]:
    if len(reply) < 4 or reply[0] != CMD_POWER_RET_PARAM or reply[1] != 0x04:
        raise FeatureError(f"自动关机回复格式错误：{reply.hex(' ').upper()}")
    a, b = reply[2], reply[3]
    return {
        "时段一代码": a,
        "时段一": AUTO_POWER_MODES.get(a, f"未知 0x{a:02X}"),
        "时段二代码": b,
        "时段二": AUTO_POWER_MODES.get(b, f"未知 0x{b:02X}"),
        "说明": "两个时段的具体语义（佩戴/未佩戴）未在 XM6 实机确认",
    }


def query_auto_power_off(client: SonyMdrClient) -> dict[str, Any]:
    """26 04 -> 27 04 <periodA> <periodB>."""
    _require_v2(client, "自动关机")
    return parse_auto_power_off(
        _command(client, b"\x26\x04", {CMD_POWER_RET_PARAM}, feature="自动关机")
    )


def set_auto_power_off(
    client: SonyMdrClient, period_a: int, period_b: int
) -> None:
    """28 04 <periodA> <periodB>; values 0..5, 5 = off."""
    _require_v2(client, "自动关机")
    for value in (period_a, period_b):
        if int(value) not in AUTO_POWER_MODES:
            raise ValueError(f"自动关机时段必须是 0..5，收到 {value}")
    _command(
        client,
        bytes(
            [CMD_POWER_SET_PARAM, 0x04, int(period_a), int(period_b)]
        ),
        {CMD_POWER_RET_PARAM, CMD_POWER_NTFY_PARAM},
        feature="设置自动关机",
    )


# --------------------------------------------------------- codec / connection
def parse_audio_codec(reply: bytes) -> dict[str, Any]:
    if len(reply) < 3 or reply[0] != CMD_COMMON_RET_STATUS or reply[1] != 0x02:
        raise FeatureError(f"编解码器回复格式错误：{reply.hex(' ').upper()}")
    code = reply[2]
    return {"代码": code, "编解码器": CODEC_NAMES.get(code, f"未知 0x{code:02X}")}


def query_audio_codec(client: SonyMdrClient) -> dict[str, Any]:
    """14 02 -> 15 02 <AudioCodec>."""
    _require_v2(client, "音频编解码")
    return parse_audio_codec(
        _command(client, b"\x14\x02", {CMD_COMMON_RET_STATUS}, feature="音频编解码")
    )


def parse_connection_mode(reply: bytes) -> dict[str, Any]:
    if len(reply) < 3 or reply[0] != CMD_AUDIO_RET_PARAM or reply[1] != 0x00:
        raise FeatureError(f"连接模式回复格式错误：{reply.hex(' ').upper()}")
    mode = reply[2]
    return {"代码": mode, "模式": CONNECTION_MODES.get(mode, f"未知 0x{mode:02X}")}


def query_connection_mode(client: SonyMdrClient) -> dict[str, Any]:
    """E6 00 -> E7 00 <PriorMode>."""
    _require_v2(client, "连接模式")
    return parse_connection_mode(
        _command(client, b"\xE6\x00", {CMD_AUDIO_RET_PARAM}, feature="连接模式")
    )


def set_connection_mode(client: SonyMdrClient, mode: int) -> None:
    """E8 00 <0 音质优先 / 1 连接优先 / 2 低延迟 Beta>."""
    _require_v2(client, "连接模式")
    if int(mode) not in CONNECTION_MODES:
        raise ValueError("连接模式必须是 0（音质）、1（连接）或 2（低延迟 Beta）")
    _command(
        client,
        bytes([CMD_AUDIO_SET_PARAM, 0x00, int(mode)]),
        {CMD_AUDIO_RET_PARAM, CMD_AUDIO_NTFY_PARAM},
        feature="设置连接模式",
    )


# --------------------------------------------------------- not yet supported
# ---------------------------------------------------------- voice guidance
def _voice_onoff(value: int, feature: str) -> bool:
    """OnOffSettingValue: ON=0x00, OFF=0x01 (inverted vs. booleans)."""
    if value == 0x00:
        return True
    if value == 0x01:
        return False
    raise FeatureError(f"{feature} 开关值非法：0x{value:02X}（应为 0x00 开 / 0x01 关）")


def _voice_onoff_byte(enabled: bool) -> int:
    return 0x00 if enabled else 0x01


def _voice_language_label(code: int) -> str:
    return VOICE_LANGUAGES.get(code, f"未知语言 0x{code:02X}")


def parse_voice_status(reply: bytes) -> dict[str, Any]:
    """Parse 0x43 (RET_STATUS) for inquired type 0x02 or 0x03.

    * 0x02: ``43 02 <VoiceGuidanceStatusType> <EnableDisable>``
      (we only request ``VOICE_STATUS_ON_OFF``).
    * 0x03: XM6 answers ``43 03 <VoiceGuidanceStatusType> <value>``
      (ON_OFF=0 -> EnableDisable; LANGUAGE=1 -> SupportsSwitch).
      Older firmware may answer the 3-byte ``43 03 <EnableDisable>``.
    """
    _require_len(reply, 3, "语音提示开关")
    if reply[0] != CMD_VOICE_RET_STATUS:
        raise FeatureError(f"语音提示开关回复命令错误：{reply.hex(' ').upper()}")
    inquired = reply[1]
    if inquired == VOICE_INQUIRED_LANGUAGE_SWITCH:
        _require_len(reply, 4, "语音提示开关（0x02）")
        status_type = reply[2]
        if status_type != VOICE_STATUS_ON_OFF:
            raise FeatureError(
                f"语音提示开关（0x02）状态类型错误：0x{status_type:02X}"
                "（请求的是 ON_OFF=0x00）"
            )
        return {
            "inquired_type": inquired,
            "状态类型": status_type,
            "开启": _voice_onoff(reply[3], "语音提示开关（0x02）"),
        }
    if inquired == VOICE_INQUIRED_ONOFF_ONLY:
        # XM6 firmware accepts the statusType byte for 0x03 as well.
        if len(reply) >= 4 and reply[2] in (VOICE_STATUS_ON_OFF, VOICE_STATUS_LANGUAGE):
            status_type = reply[2]
            if status_type == VOICE_STATUS_ON_OFF:
                return {
                    "inquired_type": inquired,
                    "状态类型": status_type,
                    "开启": _voice_onoff(reply[3], "语音提示开关（0x03）"),
                }
            return {
                "inquired_type": inquired,
                "状态类型": status_type,
                "支持语言切换": reply[3] == 0x01,
                "语言切换代码": reply[3],
            }
        return {
            "inquired_type": inquired,
            "开启": _voice_onoff(reply[2], "语音提示开关（0x03）"),
        }
    raise FeatureError(f"未请求的语音提示 inquired type：0x{inquired:02X}")


def parse_voice_param(reply: bytes) -> dict[str, Any]:
    """Parse 0x47 (RET_PARAM) for inquired type 0x02 or 0x20/0x21.

    * 0x02: ``47 02 <OnOffSettingValue> <VoiceGuidanceLanguage>``
    * 0x20/0x21: ``47 <type> <signed volume -2..2>``
    """
    _require_len(reply, 3, "语音提示参数")
    if reply[0] != CMD_VOICE_RET_PARAM:
        raise FeatureError(f"语音提示参数回复命令错误：{reply.hex(' ').upper()}")
    inquired = reply[1]
    if inquired in (VOICE_INQUIRED_LANGUAGE_SWITCH, VOICE_INQUIRED_ONOFF_ONLY):
        _require_len(reply, 4, "语音提示语言（0x02）")
        code = reply[3]
        if code not in VOICE_LANGUAGES:
            raise FeatureError(f"语音提示语言码非法：0x{code:02X}")
        return {
            "inquired_type": inquired,
            "开启": _voice_onoff(reply[2], "语音提示语言（0x02）"),
            "语言代码": code,
            "语言": _voice_language_label(code),
        }
    if inquired in (VOICE_INQUIRED_VOLUME, VOICE_INQUIRED_VOLUME_5STEP):
        raw = reply[2]
        volume = raw - 0x100 if raw >= 0x80 else raw
        if not -2 <= volume <= 2:
            raise FeatureError(
                f"语音提示音量超出官方范围 -2..2：{volume}（原始 0x{raw:02X}）"
            )
        return {
            "inquired_type": inquired,
            "音量": volume,
            "音量标签": VOICE_VOLUME_LABELS[volume],
        }
    raise FeatureError(f"未请求的语音提示 inquired type：0x{inquired:02X}")


def _parse_voice_language_arg(language: Any) -> int:
    if isinstance(language, bool):
        raise ValueError("语言必须是语言码或语言名称，不能是布尔值")
    if isinstance(language, int):
        code = language
    else:
        key = str(language).strip().lower().replace("_", " ")
        if key in VOICE_LANGUAGE_ALIASES:
            code = VOICE_LANGUAGE_ALIASES[key]
        else:
            raise ValueError(
                f"未知语音提示语言：{language}；可用："
                + "、".join(f"{name}=0x{code:02X}" for code, name in VOICE_LANGUAGES.items())
            )
    if code not in VOICE_LANGUAGES:
        raise ValueError(
            f"语音提示语言码必须是 0x00..0x0E 或 0xF0，收到 0x{code:02X}"
        )
    return code


def _voice_query_one(
    client: SonyMdrClient,
    payload: bytes,
    reply_cmd: int,
    feature: str,
    timeout: float = 1.2,
) -> Optional[bytes]:
    try:
        return _command(
            client,
            payload,
            {reply_cmd},
            feature=feature,
            timeout=timeout,
            msg_type=0x0E,
        )
    except FeatureError:
        return None


def _voice_write_param(client: SonyMdrClient, payload: bytes, feature: str) -> Optional[str]:
    """Send a Table 2 SET_PARAM and return an error string, if any.

    Some firmware answers only with an ACK; the caller re-queries to verify,
    so a timeout here is not treated as a failure by itself.
    """
    try:
        _command(
            client,
            payload,
            {CMD_VOICE_RET_PARAM, CMD_VOICE_NTFY_PARAM},
            feature=feature,
            timeout=1.5,
            msg_type=0x0E,
        )
        return None
    except FeatureError as exc:
        return str(exc)


def query_voice_guidance(client: SonyMdrClient) -> dict[str, Any]:
    """Read Table 2 voice guidance settings (frame type 0x0E).

    XM6 is queried in priority order: inquired type 0x02 (language switch,
    carries on/off + language), 0x20 (volume), then 0x03 (on/off only).
    Every call here is read-only.  Unsupported inquired types normally get
    an ACK but no data reply, so each probe has a short 1.2 s timeout.
    """
    _require_v2(client, "语音提示")
    result: dict[str, Any] = {
        "支持": False,
        "支持的类型代码": [],
        "支持的类型": [],
        "开关": None,
        "音量": None,
        "音量标签": None,
        "语言代码": None,
        "语言": None,
        "语言切换支持": None,
        "原始回复": {},
        "错误": [],
    }
    codes: list[int] = result["支持的类型代码"]
    labels: list[str] = result["支持的类型"]
    raw: dict[str, str] = result["原始回复"]
    errors: list[str] = result["错误"]

    # 0x02 GET_STATUS <ON_OFF>: 42 02 00 -> 43 02 00 <00/01>
    reply = _voice_query_one(
        client,
        bytes([CMD_VOICE_GET_STATUS, VOICE_INQUIRED_LANGUAGE_SWITCH, VOICE_STATUS_ON_OFF]),
        CMD_VOICE_RET_STATUS,
        "语音提示开关（0x02）",
    )
    if reply is not None:
        raw["42 02 00"] = reply.hex(" ").upper()
        try:
            parsed = parse_voice_status(reply)
            result["开关"] = parsed["开启"]
            if VOICE_INQUIRED_LANGUAGE_SWITCH not in codes:
                codes.append(VOICE_INQUIRED_LANGUAGE_SWITCH)
                labels.append("0x02 语言切换")
        except FeatureError as exc:
            errors.append(str(exc))

    # 0x02 GET_PARAM: 46 02 -> 47 02 <on/off> <language>
    reply = _voice_query_one(
        client,
        bytes([CMD_VOICE_GET_PARAM, VOICE_INQUIRED_LANGUAGE_SWITCH]),
        CMD_VOICE_RET_PARAM,
        "语音提示语言（0x02）",
    )
    if reply is not None:
        raw["46 02"] = reply.hex(" ").upper()
        try:
            parsed = parse_voice_param(reply)
            if result["开关"] is None:
                result["开关"] = parsed["开启"]
            result["语言代码"] = parsed["语言代码"]
            result["语言"] = parsed["语言"]
            if VOICE_INQUIRED_LANGUAGE_SWITCH not in codes:
                codes.append(VOICE_INQUIRED_LANGUAGE_SWITCH)
                labels.append("0x02 语言切换")
        except FeatureError as exc:
            errors.append(str(exc))

    # 0x20 GET_PARAM: 46 20 -> 47 20 <signed volume>
    for inquired in (VOICE_INQUIRED_VOLUME, VOICE_INQUIRED_VOLUME_5STEP):
        reply = _voice_query_one(
            client,
            bytes([CMD_VOICE_GET_PARAM, inquired]),
            CMD_VOICE_RET_PARAM,
            f"语音提示音量（0x{inquired:02X}）",
        )
        if reply is None:
            continue
        raw[f"46 {inquired:02X}"] = reply.hex(" ").upper()
        try:
            parsed = parse_voice_param(reply)
            result["音量"] = parsed["音量"]
            result["音量标签"] = parsed["音量标签"]
            if inquired not in codes:
                codes.append(inquired)
                labels.append(
                    "0x20 音量"
                    if inquired == VOICE_INQUIRED_VOLUME
                    else "0x21 固定 5 档音量"
                )
            break
        except FeatureError as exc:
            errors.append(str(exc))

    # 0x03 GET_PARAM: 46 03 -> 47 03 <on/off> <language>
    # XM6 exposes the full voice-guidance setting here (language included),
    # even though the APK class names 0x03 "only on/off".
    reply = _voice_query_one(
        client,
        bytes([CMD_VOICE_GET_PARAM, VOICE_INQUIRED_ONOFF_ONLY]),
        CMD_VOICE_RET_PARAM,
        "语音提示开关/语言（0x03）",
    )
    if reply is not None:
        raw["46 03"] = reply.hex(" ").upper()
        try:
            parsed = parse_voice_param(reply)
            if result["开关"] is None:
                result["开关"] = parsed["开启"]
            if result["语言代码"] is None:
                result["语言代码"] = parsed["语言代码"]
                result["语言"] = parsed["语言"]
            if VOICE_INQUIRED_ONOFF_ONLY not in codes:
                codes.append(VOICE_INQUIRED_ONOFF_ONLY)
                labels.append("0x03 语言/开关")
        except FeatureError as exc:
            errors.append(str(exc))

    # 0x03 GET_STATUS with statusType: 42 03 00 -> 43 03 00 <on/off>
    reply = _voice_query_one(
        client,
        bytes(
            [
                CMD_VOICE_GET_STATUS,
                VOICE_INQUIRED_ONOFF_ONLY,
                VOICE_STATUS_ON_OFF,
            ]
        ),
        CMD_VOICE_RET_STATUS,
        "语音提示开关（0x03/ON_OFF）",
    )
    if reply is not None:
        raw["42 03 00"] = reply.hex(" ").upper()
        try:
            parsed = parse_voice_status(reply)
            if result["开关"] is None:
                result["开关"] = parsed["开启"]
            if VOICE_INQUIRED_ONOFF_ONLY not in codes:
                codes.append(VOICE_INQUIRED_ONOFF_ONLY)
                labels.append("0x03 语言/开关")
        except FeatureError as exc:
            errors.append(str(exc))

    # 0x03 GET_STATUS LANGUAGE: 42 03 01 -> 43 03 01 <supports switch>
    reply = _voice_query_one(
        client,
        bytes(
            [
                CMD_VOICE_GET_STATUS,
                VOICE_INQUIRED_ONOFF_ONLY,
                VOICE_STATUS_LANGUAGE,
            ]
        ),
        CMD_VOICE_RET_STATUS,
        "语音提示语言切换（0x03/LANGUAGE）",
    )
    if reply is not None:
        raw["42 03 01"] = reply.hex(" ").upper()
        try:
            parsed = parse_voice_status(reply)
            result["语言切换支持"] = parsed.get("支持语言切换")
            if VOICE_INQUIRED_ONOFF_ONLY not in codes:
                codes.append(VOICE_INQUIRED_ONOFF_ONLY)
                labels.append("0x03 语言/开关")
        except FeatureError as exc:
            errors.append(str(exc))

    result["支持"] = bool(codes)
    if not result["支持"]:
        detail = "；".join(errors) if errors else "耳机未返回任何 Table 2 数据帧"
        raise UnsupportedFeatureError(
            f"语音提示（Table 2/0x0E）不可用：{detail}"
        )
    return result


def set_voice_guidance(
    client: SonyMdrClient,
    enabled: Optional[bool] = None,
    volume: Optional[int] = None,
    language: Any = None,
    *,
    feedback_sound: bool = False,
) -> dict[str, Any]:
    """Safely write Table 2 voice guidance settings, then re-query.

    ``language`` accepts a code (0x00..0x0E / 0xF0) or a name such as
    ``"中文"``/``"chinese"``.  On XM6 the language-switch type (0x02) carries
    both on/off and language in one SET_PARAM; 0x03 is used only when 0x02 is
    unavailable.  ``feedback_sound`` is the extra OnOff byte in the 0x20
    volume write (official app calls it feedbackSound); it defaults to off.
    """
    _require_v2(client, "语音提示")
    if enabled is None and volume is None and language is None:
        return query_voice_guidance(client)

    current = query_voice_guidance(client)
    codes = set(current["支持的类型代码"])
    cur_enabled = current["开关"]
    cur_language = current["语言代码"]
    cur_volume = current["音量"]
    writes: list[str] = []
    verify_enabled: Optional[bool] = None

    language_code: Optional[int] = None
    if language is not None:
        language_code = _parse_voice_language_arg(language)
        target_enabled = cur_enabled if enabled is None else bool(enabled)
        if enabled is not None:
            verify_enabled = target_enabled
        if target_enabled is None:
            raise FeatureError("无法确定语音提示当前开关，不能安全写语言")
        if VOICE_INQUIRED_LANGUAGE_SWITCH not in codes:
            raise UnsupportedFeatureError(
                "耳机未响应语音提示语言切换（0x02），不能写语言"
            )
        if cur_language == language_code and (
            enabled is None or cur_enabled == target_enabled
        ):
            writes.append("语言/开关已是目标值，未发送 0x48 02")
        else:
            err = _voice_write_param(
                client,
                bytes(
                    [
                        CMD_VOICE_SET_PARAM,
                        VOICE_INQUIRED_LANGUAGE_SWITCH,
                        _voice_onoff_byte(target_enabled),
                        language_code,
                    ]
                ),
                "设置语音提示语言（0x02）",
            )
            writes.append(
                "已发送 0x48 02"
                + (f"（等待回复异常：{err}）" if err else "")
            )
        # The 0x02 write already carried the on/off value.
        enabled = None

    if enabled is not None:
        target_enabled = bool(enabled)
        verify_enabled = target_enabled
        if cur_enabled == target_enabled:
            writes.append("开关已是目标值，未写入")
        elif VOICE_INQUIRED_LANGUAGE_SWITCH in codes and cur_language is not None:
            err = _voice_write_param(
                client,
                bytes(
                    [
                        CMD_VOICE_SET_PARAM,
                        VOICE_INQUIRED_LANGUAGE_SWITCH,
                        _voice_onoff_byte(target_enabled),
                        cur_language,
                    ]
                ),
                "设置语音提示开关（0x02）",
            )
            writes.append("已发送 0x48 02" + (f"（等待回复异常：{err}）" if err else ""))
        elif VOICE_INQUIRED_ONOFF_ONLY in codes:
            err = _voice_write_param(
                client,
                bytes(
                    [
                        CMD_VOICE_SET_PARAM,
                        VOICE_INQUIRED_ONOFF_ONLY,
                        _voice_onoff_byte(target_enabled),
                    ]
                ),
                "设置语音提示开关（0x03）",
            )
            writes.append("已发送 0x48 03" + (f"（等待回复异常：{err}）" if err else ""))
        else:
            raise UnsupportedFeatureError(
                "耳机未响应语音提示开关（0x02/0x03），不能写开关"
            )

    if volume is not None:
        vol = int(volume)
        if not -2 <= vol <= 2:
            raise ValueError("语音提示音量必须是 -2..2（官方 5 档）")
        volume_type = (
            VOICE_INQUIRED_VOLUME
            if VOICE_INQUIRED_VOLUME in codes
            else VOICE_INQUIRED_VOLUME_5STEP
        )
        if volume_type not in codes:
            raise UnsupportedFeatureError(
                "耳机未响应语音提示音量（0x20/0x21），不能写音量"
            )
        if cur_volume == vol:
            writes.append("音量已是目标值，未写入")
        else:
            err = _voice_write_param(
                client,
                bytes(
                    [
                        CMD_VOICE_SET_PARAM,
                        volume_type,
                        vol & 0xFF,
                        _voice_onoff_byte(feedback_sound),
                    ]
                ),
                "设置语音提示音量",
            )
            writes.append(
                f"已发送 0x48 {volume_type:02X}"
                + (f"（等待回复异常：{err}）" if err else "")
            )

    # Give the headset a moment, then verify every requested value.
    time.sleep(0.25)
    after = query_voice_guidance(client)
    if verify_enabled is not None and after["开关"] != verify_enabled:
        raise FeatureError(
            f"语音提示开关写入未生效：目标 {verify_enabled}，当前 {after['开关']}"
        )
    if language_code is not None and after["语言代码"] != language_code:
        raise FeatureError(
            f"语音提示语言写入未生效：目标 0x{language_code:02X}，"
            f"当前 {after['语言代码']}"
        )
    if volume is not None and after["音量"] != int(volume):
        raise FeatureError(f"语音提示音量写入未生效：目标 {volume}，当前 {after['音量']}")
    after["写入"] = writes
    return after


def query_touch_settings(client: SonyMdrClient) -> dict[str, Any]:
    """Assignable touch/button settings are not verified for XM6."""
    raise UnsupportedFeatureError(
        "触摸/按键自定义使用 SYSTEM 0x03 ASSIGNABLE_SETTINGS，"
        "payload 为 F8 03 <preset> <countA> <countB> [action,function]* "
        "[action,function,count,function...]*；XM6 的 preset/动作集合尚未实机确认，"
        "为避免误改按键，未提供写入。"
    )


def query_multi_point(client: SonyMdrClient) -> dict[str, Any]:
    raise UnsupportedFeatureError(
        "多点连接状态属于高风险/未确认区域；V2 控制通道需要 0x98 系列或 Table 2 外设管理，未实现。"
    )


def query_spatial_audio(client: SonyMdrClient) -> dict[str, Any]:
    raise UnsupportedFeatureError(
        "头部追踪/空间音频走独立 HID 传感器（Android Head Tracker HID），"
        "不是 Tandem RFCOMM 指令；Windows 需要单独打开 HID 传感器。"
    )
