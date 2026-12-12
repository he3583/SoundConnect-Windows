"""Read-only Sony Tandem v2 capability explorer (WH-1000XM6 focus).

This module only sends GET/handshake frames.  It never sends SET, firmware,
reset, power-off, restart or unknown-write payloads.  It uses the existing
``app.sony_mdr.SonyMdrClient`` transport and does not modify ``ui.py``,
``features.py`` or ``sony_mdr.py``.

Run:
    python -m app.experimental
    python -m app.experimental --json
    python -m app.experimental --include-unsupported

Protocol sources (APK 13-0-2 jadx):
  * CONNECT_GET_CAPABILITY_INFO     0x02 / 0x03   ff0/C16854a.java:19, ff0/C16858e.java:22
  * CONNECT_GET_SUPPORT_FUNCTION    0x06 / 0x07   ff0/C16857d.java:19, ff0/C16865l.java:25
  * POWER_GET_PARAM                 0x26 / 0x27   vf0/C30507b.java:64
  * EQEBB_GET_PARAM                 0x56 / 0x57   gf0/C17293d.java:19
  * AUDIO_GET_PARAM                 0xE6 / 0xE7   cf0/C6271b.java:19
  * SYSTEM_GET_PARAM                0xF6 / 0xF7   ag0/C0134c.java:19
  * SYSTEM_GET_STATUS (Table2)      0xF2 / 0xF3   tg0/C29385h.java:19
  * POWER_GET_PARAM (Table2)        0x26 / 0x27   ng0/C24592b.java:21
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any

try:  # package import: python -m app.experimental
    from .sony_mdr import SonyMdrClient
    from .discover import list_devices
except ImportError:  # direct script: python app\experimental.py
    from sony_mdr import SonyMdrClient
    from discover import list_devices


# ---------------------------------------------------------------------------
# Capability byte maps, generated from p105v2/FunctionType.java.
# ---------------------------------------------------------------------------
TABLE1_FUNCTIONS = {
    0x10: "CONCIERGE_DATA",
    0x11: "CONNECTION_STATUS",
    0x12: "CODEC_INDICATOR",
    0x13: "UPSCALING_INDICATOR",
    0x14: "BLE_SETUP",
    0x15: "TUTORIAL_CONTENTS_SELECT_ON_CONCIERGE",
    0x16: "CONNECTION_ESTABLISHED_TIME",
    0x17: "UNNECESSARY_AUTO_RECONNECTION",
    0x18: "DEVICE_SPECIAL_MODE",
    0x19: "PHONE_AND_CONNECTED_DEVICE_INFOMATION_FOR_CLASSIC",
    0x1A: "TANDEM_RECONNECTION_REQUEST",
    0x1B: "DISPLAY_FW_VERSION",
    0x20: "BATTERY_LEVEL_INDICATOR",
    0x21: "LEFT_RIGHT_BATTERY_LEVEL_INDICATOR",
    0x22: "CRADLE_BATTERY_LEVEL_INDICATOR",
    0x23: "POWER_OFF",
    0x24: "AUTO_POWER_OFF",
    0x25: "AUTO_POWER_OFF_WITH_WEARING_DETECTION",
    0x26: "POWER_SAVING_MODE_ON_OFF",
    0x27: "TANDEM_KEEP_ALIVE",
    0x28: "BATTERY_LEVEL_WITH_THRESHOLD",
    0x29: "LR_BATTERY_LEVEL_WITH_THRESHOLD",
    0x2A: "CRADLE_BATTERY_LEVEL_WITH_THRESHOLD",
    0x2B: "BATTERY_SAFE_MODE",
    0x2C: "CARING_CHARGE",
    0x2D: "BT_STANDBY",
    0x2E: "STAMINA",
    0x2F: "AUTOMATIC_TOUCH_PANEL_BACKLIGHT_TURN_OFF",
    0x30: "FW_UPDATE_TANDEM",
    0x32: "FW_UPDATE_MTK_TRANSFER_WITHOUT_DISCONNECTION",
    0x34: "FW_UPDATE_MTK_TRANSFER_WITHOUT_DISCONNECTION_AUTO_UPDATE",
    0x35: "FW_UPDATE_MTK_TRANSFER_WITH_REPAIR_MODE",
    0x36: "FW_UPDATE_MTK_TRANSFER_WITH_AC_CONNECTION_CHECK",
    0x37: "FW_UPDATE_TANDEM_TRANSFER_USING_COMMON_TABLE",
    0x38: "FW_UPDATE_USING_MC_APP",
    0x40: "TWS_SUPPORTS_A2DP_LEA_UNI_LEA_BROAD_WITH_CTKD",
    0x41: "HBS_SUPPORTS_A2DP_LEA_UNI_LEA_BROAD_WITH_CTKD",
    0x42: "CLASSIC_ONLY_LE_CLASSIC_SETTING",
    0x43: "TWS_SUPPORTS_LEA_UNI_LEA_BROAD",
    0x44: "CHANGE_TANDEM_CONNECTION_PROFILE_FOR_ANDROID",
    0x45: "BGM_MODE_CANT_BE_USED_WITH_LEA_CONNECTION",
    0x46: "HEAD_TRACKER_CANT_BE_USED_WITH_LEA_CONNECTION",
    0x47: "PAIRING_DEVICE_MANAGEMENT_CANT_BE_USED_WITH_LEA_CONNECTION",
    0x48: "SOUND_AR_CANT_BE_USED_WITH_LEA_CONNECTION",
    0x49: "AUTO_PLAY_CANT_BE_USED_WITH_LEA_CONNECTION",
    0x4A: "GATT_CONNECTABLE_CANT_BE_USED_WITH_LEA_CONNECTION",
    0x4B: "SOUND_AR_OPTIMIZATION_CANT_BE_USED_WITH_LEA_CONNECTION",
    0x4C: "QUICK_ACCESS_CANT_BE_USED_WITH_LEA_CONNECTION",
    0x4D: "CONNECTION_MODE_CANT_BE_USED_WITH_LEA_CONNECTION",
    0x4E: "VOICE_ASSISTANT_SETTINGS_CANT_BE_USED_WITH_LEA_CONNECTION",
    0x4F: "VOICE_ASSISTANT_WAKE_WORD_CANT_BE_USED_WITH_LEA_CONNECTION",
    0x50: "PRESET_EQ",
    0x51: "EBB",
    0x52: "PRESET_EQ_NON_CUSTOMIZABLE",
    0x53: "PRESET_EQ_AND_ULT_MODE",
    0x54: "SOUND_EFFECT",
    0x55: "CUSTOM_EQ",
    0x56: "TURN_KEY_EQ",
    0x57: "PRESET_EQ_AND_ERRORCODE",
    0x58: "ULT_SOUND_EFFECT_ASSIGN",
    0x59: "CUSTOMIZABLE_SOUND_EFFECT",
    0x61: "NOISE_CANCELLING_ONOFF",
    0x62: "NOISE_CANCELLING_ONOFF_AND_AMBIENT_SOUND_MODE_ONOFF",
    0x63: "NOISE_CANCELLING_DUAL_SINGLE_OFF_AND_AMBIENT_SOUND_MODE_ONOFF",
    0x64: "NOISE_CANCELLING_ONOFF_AND_AMBIENT_SOUND_MODE_LEVEL_ADJUSTMENT",
    0x65: "NOISE_CANCELLING_DUAL_SINGLE_OFF_AMBIENT_SOUND_MODE_LEVEL_ADJUSTMENT",
    0x66: "AMBIENT_SOUND_MODE_ONOFF",
    0x67: "AMBIENT_SOUND_MODE_LEVEL_ADJUSTMENT",
    0x68: "MODE_NC_ASM_NOISE_CANCELLING_DUAL_AUTO_AMBIENT_SOUND_MODE_LEVEL_ADJUSTMENT",
    0x69: "AMBIENT_SOUND_CONTROL_MODE_SELECT",
    0x6A: "MODE_NC_ASM_NOISE_CANCELLING_DUAL_SINGLE_AMBIENT_SOUND_MODE_LEVEL_ADJUSTMENT",
    0x6B: "MODE_NC_ASM_NOISE_CANCELLING_DUAL_AMBIENT_SOUND_MODE_LEVEL_ADJUSTMENT",
    0x6C: "MODE_NC_NCSS_ASM_NOISE_CANCELLING_DUAL_AMBIENT_SOUND_MODE_LEVEL_ADJUSTMENT_WITH_TEST_MODE",
    0x6D: "MODE_NC_ASM_NOISE_CANCELLING_DUAL_AMBIENT_SOUND_MODE_LEVEL_ADJUSTMENT_NOISE_ADAPTATION",
    0x70: "AUTO_NCASM",
    0x71: "ADAPTIVE_CONTROL_WITH_PARAMETER_NOTIFICATION",
    0x72: "HEART_RATE_SENSOR_SETTING",
    0x73: "HEART_RATE_PROFILE_SETTING",
    0x74: "HEART_RATE_SENSOR_TEST",
    0x75: "HEART_RATE_SENSOR_GREEN_LIGHT",
    0x80: "NC_OPTIMIZER_PERSONAL_BAROMETRIC",
    0x81: "NC_OPTIMIZER_PERSONAL",
    0x82: "NC_OPTIMIZER_BAROMETRIC",
    0x83: "SOUND_FIELD_OPTIMIZATION",
    0x84: "TV_SOUND_BOOSTER",
    0x90: "FIXED_MESSAGE",
    0x91: "VIBRATOR_ALERT_NOTIFICATION",
    0x92: "FIXED_MESSAGE_WITH_LR_SELECTION",
    0x93: "VOICE_ASSISTANT_ALERT_NOTIFICATION",
    0x94: "LE_AUDIO_ALERT_NOTIFICATION",
    0xA1: "PLAYBACK_CONTROLLER_WITH_CALL_VOLUME_ADJUSTMENT",
    0xA2: "PLAYBACK_CONTROLLER_WITH_CALL_VOLUME_ADJUSTMENT_AND_MUTE",
    0xA3: "PLAYBACK_CONTROLLER_WITH_CALL_VOLUME_ADJUSTMENT_AND_FUNCTION_CHANGE",
    0xA4: "PLAYBACK_CONTROLLER_WITH_FUNCTION_CHANGE",
    0xB0: "SAR",
    0xB1: "AUTO_PLAY",
    0xB2: "GATT_CONNECTABLE",
    0xB3: "SAR_OPTIMIZATION_COMPASS_ACCEL_TYPE",
    0xB5: "HEAD_TRACKER_COMPASS_ACCEL_TYPE",
    0xB6: "SAR_OPTIMIZATION_ACCEL_TYPE",
    0xB7: "HEAD_TRACKER_ACCEL_TYPE",
    0xB8: "INTEGRATED_AUTO_PLAY",
    0xC1: "ACTION_LOG_NOTIFIER",
    0xC2: "TIME_SERIES_OPERATIONLOG_NOTIFIER",
    0xC3: "SOUND_DROPOUT_NOTIFIER",
    0xD1: "GENERAL_SETTING_1",
    0xD2: "GENERAL_SETTING_2",
    0xD3: "GENERAL_SETTING_3",
    0xD4: "GENERAL_SETTING_4",
    0xE1: "CONNECTION_MODE_SOUND_QUALITY_CONNECTION_QUALITY",
    0xE2: "UPSCALING_AUTO_OFF",
    0xE3: "CONNECTION_MODE_SOUND_QUALITY_SOUND_WITH_LDAC_STATUS_QUALITY_CONNECTION_QUALITY",
    0xE4: "BGM_MODE_SMALL_MIDDLE_LARGE",
    0xE5: "UPMIX_CINEMA",
    0xE6: "LISTENING_OPTION",
    0xE7: "CONNECTION_MODE_CLASSIC_AUDIO_LE_AUDIO",
    0xE8: "VOICE_CONTENTS",
    0xE9: "SOUND_LEAKAGE_REDUCTION",
    0xEA: "LISTENING_OPTION_ASSIGN_CUSTOMIZABLE",
    0xEB: "BGM_MODE_SMALL_MIDDLE_LARGE_AND_ERRORCODE",
    0xEC: "UPMIX_SERIES",
    0xED: "UPSCALING_AUTO_OFF_WITH_STATUS_DISABLE_REASON",
    0xF0: "VIBRATOR_ON_OFF",
    0xF1: "PLAYBACK_CONTROL_BY_WEARING_REMOVING_HEADPHONE_ON_OFF",
    0xF2: "SMART_TALKING_MODE_TYPE1",
    0xF3: "ASSIGNABLE_SETTING",
    0xF4: "VOICE_ASSISTANT_SETTINGS",
    0xF5: "VOICE_ASSISTANT_WAKE_WORD_ON_OFF",
    0xF6: "WEARING_STATUS_DETECTOR",
    0xF7: "EARPIECE_SELECTION",
    0xF8: "CALL_SETTINGS",
    0xF9: "RESET_SETTINGS",
    0xFA: "AUTO_VOLUME",
    0xFB: "FACE_TAP_TEST_MODE",
    0xFC: "SMART_TALKING_MODE_TYPE2",
    0xFD: "QUICK_ACCESS",
    0xFE: "ASSIGNABLE_SETTING_WITH_LIMITATION",
    0xFF: "HEAD_GESTURE_ON_OFF_TRAINING",
}

TABLE2_FUNCTIONS = {
    0x20: "AUTO_STANDBY",
    0x21: "CHARGE_IN_USE",
    0x22: "CARING_CHARGE_WITH_THRESHOLD",
    0x23: "USB_SUBMERSION",
    0x24: "USB_OVERHEAT_DETECTION",
    0x30: "PAIRING_DEVICE_MANAGEMENT_CLASSIC_BT",
    0x31: "SOURCE_SWITCH_CONTROL",
    0x32: "PAIRING_DEVICE_MANAGEMENT_WITH_BLUETOOTH_CLASS_OF_DEVICE_CLASSIC_BT",
    0x33: "PAIRING_DEVICE_MANAGEMENT_WITH_BLUETOOTH_CLASS_OF_DEVICE_CLASSIC_LE",
    0x34: "MUSIC_HAND_OVER_SETTING",
    0x40: "VOICE_GUIDANCE_SETTING_MTK_TRANSFER_WITHOUT_DISCONNECTION_NOT_SUPPORT_LANGUAGE_SWITCH",
    0x41: "VOICE_GUIDANCE_SETTING_MTK_TRANSFER_WITHOUT_DISCONNECTION_SUPPORT_LANGUAGE_SWITCH",
    0x42: "VOICE_GUIDANCE_SETTING_MTK_TRANSFER_WITHOUT_DISCONNECTION_SUPPORT_LANGUAGE_SWITCH_AND_VOLUME_ADJUSTMENT",
    0x43: "VOICE_GUIDANCE_VOLUME_SETTING_MTK_FIXED_TO_5_STEPS",
    0x44: "VOICE_GUIDANCE_SETTING_SUPPORT_LANGUAGE_SWITCH",
    0x45: "VOICE_GUIDANCE_SETTING_ONLY_ON_OFF_SWITCH",
    0x46: "VOICE_GUIDANCE_BATTERY_LEVEL_VOICE",
    0x47: "VOICE_GUIDANCE_POWER_ON_OFF_SOUND",
    0x48: "VOICE_GUIDANCE_SOUND_EFFECT_ULT_BEEP_ON_OFF",
    0x50: "SAFE_LISTENING_HBS_1",
    0x51: "SAFE_LISTENING_TWS_1",
    0x52: "SAFE_LISTENING_HBS_2",
    0x53: "SAFE_LISTENING_TWS_2",
    0x54: "SAFE_VOLUME_CONTROL",
    0x55: "MAX_VOLUME_LEVEL_LIMIT",
    0x60: "LE_AUDIO_CONNECTION_STATE_NOTIFICATION",
    0x61: "LE_AUDIO_SWITCH_SUPPORTED_COMPATIBILITY",
    0x62: "LE_AUDIO_CONNECTION_MODE",
    0x63: "GET_IDENTITY_RESOLVING_KEY",
    0x64: "PAS_SUPPORTS_A2DP_LEA_UNI_LEA_BROAD_WITH_CTKD",
    0x6F: "LINK_AUTO_SWITCH_CANT_BE_USED_WITH_LEA_CONNECTION",
    0x70: "DJ_CONTROL",
    0x71: "ILLUMINATION",
    0x72: "KARAOKE",
    0x73: "DJ_CONTROL_WITH_STATUS_DISABLE_REASON",
    0x74: "KARAOKE_WITH_STATUS_DISABLE_REASON",
    0x75: "LIVE_KARAOKE",
    0xF0: "WEARING_STATUS_CHECKER",
    0xF1: "REPEAT_TAP_TRAINING_MODE",
    0xF2: "QUICK_ACCESS_EASY_SETTING",
    0xF3: "AUTO_VOLUME_OPTIMIZER",
    0xF4: "AUTO_VOLUME_WITH_LIMITATION",
    0xF5: "SONY_VOICE_ASSISTANT",
    0xF6: "WEARING_POSITION",
    0xF7: "LINK_AUTO_SWITCH_FOR_SPEAKER",
    0xF8: "LINK_AUTO_SWITCH_FOR_HEADSETS",
    0xF9: "MIC_ON_OFF_BY_HEADPHONE_OPERATION",
    0xFA: "FUNCTION_CHANGE",
    0xFB: "USB_BROWSER",
    0xFC: "LIGHTING_MODE",
    0xFD: "VOICE_ASSISTANT_WITH_SPECIFIC_SETUP_LINK_SUPPORT",
    0xFE: "LIGHTING_DEFAULT_COLOR",
    0xFF: "WEARING_POSITION_WITHOUT_FITTING_SUPPORTER",
}


# ---------------------------------------------------------------------------
# Small value maps used by the read-only decoders.
# ---------------------------------------------------------------------------
ON_OFF = {0x00: "ON", 0x01: "OFF"}
ENABLE_DISABLE = {0x00: "ENABLE", 0x01: "DISABLE"}
ROOM_SIZE = {0x00: "SMALL", 0x01: "MIDDLE", 0x02: "LARGE"}

# AutoPowerOffWearingDetectionElements.java:6-13.
AUTO_POWER_OFF_ELEMENTS = {
    0x00: "5 分钟",
    0x01: "30 分钟",
    0x02: "60 分钟",
    0x03: "180 分钟",
    0x04: "15 分钟",
    0x10: "取下耳机后关闭",
    0x11: "关闭",
}

# AudioExclusiveFunctionType.java.
AUDIO_EXCLUSIVE_FUNCTIONS = {
    0x00: "EQUALIZER",
    0x01: "DSEE",
    0x02: "HEAD_TRACKER",
    0x03: "LE_AUDIO",
    0x04: "IMMERSIVE_AUDIO",
    0x05: "SAR_OPTIMIZATION",
    0x06: "GOOGLE_ASSISTANT",
    0x07: "SPATIAL_AUDIO",
    0x08: "BGM_MODE",
    0x09: "UPMIX_CINEMA",
    0x0A: "SONY_VOICE_ASSISTANT",
    0x0B: "TENCENT_XIAOWEI",
    0x0C: "VOICE_CONTENTS",
    0x0D: "SOUND_LEAKAGE_REDUCTION",
    0x0E: "BRAVIA_3D_SURROUND",
    0x0F: "UPMIX_SERIES",
}

# VoiceAssistant.java.
VOICE_ASSISTANTS = {
    0x30: "VOICE_RECOGNITION",
    0x31: "GOOGLE_ASSISTANT",
    0x32: "AMAZON_ALEXA",
    0x33: "TENCENT_XIAOWEI",
    0x34: "SONY_VOICE_ASSISTANT",
    0x3F: "ENABLED_IN_OTHER_DEVICE",
}

# WearingStatusCode.java (Table2 SYSTEM 0x00).
WEARING_STATUS = {
    0x00: "NORMAL",
    0x01: "ILLEGAL",
    0x02: "LEFT_SIDE_NOT_WEAR",
    0x03: "RIGHT_SIDE_NOT_WEAR",
    0x04: "BOTH_NOT_WEAR",
}


class ReadOnlyProbeError(RuntimeError):
    """A GET did not produce a usable reply."""


def _hex(data: bytes) -> str:
    return data.hex(" ").upper()


def _read(
    client: SonyMdrClient,
    payload: bytes,
    reply_cmd: int,
    *,
    table: int = 1,
    timeout: float = 1.5,
) -> bytes:
    """Send one GET frame and return the payload reply.

    The caller must pass a GET payload.  This helper deliberately does not
    expose a SET path, so a typo cannot turn a probe into a write.
    """
    if table == 2:
        reply = client.command2(payload, {reply_cmd}, timeout=timeout)
    else:
        reply = client.command(payload, {reply_cmd}, timeout=timeout)
    if not reply:
        raise ReadOnlyProbeError(f"{_hex(payload)} 返回空 payload")
    return reply


# ---------------------------------------------------------------------------
# Capability exchange
# ---------------------------------------------------------------------------
def query_capability_info(client: SonyMdrClient) -> dict[str, Any]:
    """CONNECT_GET_CAPABILITY_INFO: 02 00 -> 03 00 <ver> <len> <unique-id>."""
    reply = _read(client, b"\x02\x00", 0x03, timeout=3.0)
    if len(reply) < 4 or reply[0] != 0x03 or reply[1] != 0x00:
        raise ReadOnlyProbeError(f"能力信息格式不符：{_hex(reply)}")
    length = reply[3]
    unique_id = reply[4 : 4 + length].decode("utf-8", "replace")
    return {"version": reply[2], "unique_id": unique_id, "raw": _hex(reply)}


def parse_support_function(reply: bytes, table: int = 1) -> list[dict[str, Any]]:
    """Parse 07 00 <count> [<function><value>]*count."""
    if len(reply) < 3 or reply[0] != 0x07 or reply[1] != 0x00:
        raise ReadOnlyProbeError(f"支持功能格式不符：{_hex(reply)}")
    count = reply[2]
    expected = 3 + count * 2
    if len(reply) != expected:
        raise ReadOnlyProbeError(
            f"支持功能长度不符：count={count}, len={len(reply)}, expected={expected}"
        )
    names = TABLE2_FUNCTIONS if table == 2 else TABLE1_FUNCTIONS
    out: list[dict[str, Any]] = []
    for i in range(count):
        code = reply[3 + i * 2]
        value = reply[4 + i * 2]
        out.append(
            {
                "byte": code,
                "name": names.get(code, f"UNKNOWN_0x{code:02X}"),
                "value": value,
            }
        )
    return out


def query_support_functions(
    client: SonyMdrClient, table: int = 1
) -> list[dict[str, Any]]:
    """CONNECT_GET_SUPPORT_FUNCTION: 06 00 -> 07 00 <count> ..."""
    reply = _read(
        client, b"\x06\x00", 0x07, table=2 if table == 2 else 1, timeout=4.0
    )
    return parse_support_function(reply, table)


# ---------------------------------------------------------------------------
# Hidden / read-only feature probes
# ---------------------------------------------------------------------------
def query_auto_power_off(
    client: SonyMdrClient, subtype: int = 0x05
) -> dict[str, Any]:
    """POWER 0x26 <04|05> -> 0x27 <subtype> <a> <b>.

    XM6 returns ``27 04/05 10 00``.  ``0x10`` is
    AutoPowerOffWearingDetectionElements.POWER_OFF_WHEN_REMOVED_FROM_EARS,
    not "off" (the existing features.py map labels it as off).
    """
    reply = _read(client, bytes([0x26, subtype]), 0x27, timeout=2.0)
    if len(reply) < 4 or reply[0] != 0x27 or reply[1] != subtype:
        raise ReadOnlyProbeError(f"自动关机格式不符：{_hex(reply)}")
    a, b = reply[2], reply[3]
    return {
        "subtype": subtype,
        "a": a,
        "b": b,
        "a_text": AUTO_POWER_OFF_ELEMENTS.get(a, f"未知 0x{a:02X}"),
        "b_text": AUTO_POWER_OFF_ELEMENTS.get(b, f"未知 0x{b:02X}"),
        "raw": _hex(reply),
    }


def query_bgm_mode(client: SonyMdrClient) -> dict[str, Any]:
    """AUDIO BGM_MODE_AND_ERRORCODE: E6 09 -> E7 09 <onoff> <room>."""
    reply = _read(client, b"\xE6\x09", 0xE7, timeout=2.0)
    if len(reply) < 4 or reply[0] != 0xE7 or reply[1] != 0x09:
        raise ReadOnlyProbeError(f"BGM 模式格式不符：{_hex(reply)}")
    onoff, room = reply[2], reply[3]
    return {
        "onoff": onoff,
        "onoff_text": ON_OFF.get(onoff, f"未知 0x{onoff:02X}"),
        "room": room,
        "room_text": ROOM_SIZE.get(room, f"未知 0x{room:02X}"),
        "raw": _hex(reply),
    }


def query_upmix_cinema(client: SonyMdrClient) -> dict[str, Any]:
    """AUDIO UPMIX_CINEMA: E6 04 -> E7 04 <count> <function>*count."""
    reply = _read(client, b"\xE6\x04", 0xE7, timeout=2.0)
    if len(reply) < 3 or reply[0] != 0xE7 or reply[1] != 0x04:
        raise ReadOnlyProbeError(f"UPMIX 格式不符：{_hex(reply)}")
    count = reply[2]
    funcs = [
        AUDIO_EXCLUSIVE_FUNCTIONS.get(b, f"UNKNOWN_0x{b:02X}")
        for b in reply[3 : 3 + count]
    ]
    return {"count": count, "functions": funcs, "raw": _hex(reply)}


def query_quick_access(client: SonyMdrClient) -> dict[str, Any]:
    """SYSTEM QUICK_ACCESS: F6 0D -> F7 0D <count> <function>*count."""
    reply = _read(client, b"\xF6\x0D", 0xF7, timeout=2.0)
    if len(reply) < 3 or reply[0] != 0xF7 or reply[1] != 0x0D:
        raise ReadOnlyProbeError(f"快速访问格式不符：{_hex(reply)}")
    count = reply[2]
    return {"count": count, "functions": list(reply[3 : 3 + count]), "raw": _hex(reply)}


def query_head_gesture(client: SonyMdrClient) -> dict[str, Any]:
    """SYSTEM HEAD_GESTURE_ON_OFF: F6 0F -> F7 0F <EnableDisable>."""
    reply = _read(client, b"\xF6\x0F", 0xF7, timeout=2.0)
    if len(reply) < 3 or reply[0] != 0xF7 or reply[1] != 0x0F:
        raise ReadOnlyProbeError(f"头部手势格式不符：{_hex(reply)}")
    value = reply[2]
    return {
        "value": value,
        "text": ENABLE_DISABLE.get(value, f"未知 0x{value:02X}"),
        "raw": _hex(reply),
    }


def query_voice_assistant(client: SonyMdrClient) -> dict[str, Any]:
    """SYSTEM VOICE_ASSISTANT_SETTINGS: F6 04 -> F7 04 <assistant>."""
    reply = _read(client, b"\xF6\x04", 0xF7, timeout=2.0)
    if len(reply) < 3 or reply[0] != 0xF7 or reply[1] != 0x04:
        raise ReadOnlyProbeError(f"语音助手格式不符：{_hex(reply)}")
    value = reply[2]
    return {
        "value": value,
        "text": VOICE_ASSISTANTS.get(value, f"未知 0x{value:02X}"),
        "raw": _hex(reply),
    }


def query_wearing_status(client: SonyMdrClient) -> dict[str, Any]:
    """Table2 SYSTEM_GET_STATUS: F2 00 -> F3 00 <WearingStatusCode>."""
    reply = _read(client, b"\xF2\x00", 0xF3, table=2, timeout=2.0)
    if len(reply) < 3 or reply[0] != 0xF3 or reply[1] != 0x00:
        raise ReadOnlyProbeError(f"佩戴状态格式不符：{_hex(reply)}")
    value = reply[2]
    return {
        "value": value,
        "text": WEARING_STATUS.get(value, f"未知 0x{value:02X}"),
        "raw": _hex(reply),
        "note": "XM6 未在 Table2 支持列表里声明 WEARING_STATUS_CHECKER；动态变化未验证",
    }


def query_assignable_raw(client: SonyMdrClient) -> dict[str, Any]:
    """SYSTEM ASSIGNABLE_SETTINGS: F6 03 (raw only; XM6 reply is unstable)."""
    reply = _read(client, b"\xF6\x03", 0xF7, timeout=1.5)
    return {
        "raw": _hex(reply),
        "note": "XM6 回复的末字节每次不同，且不符合 p105v2 Preset 列表解析；不要用于写回",
    }


# ---------------------------------------------------------------------------
# Optional evidence probes for features that XM6 does not advertise
# ---------------------------------------------------------------------------
def query_sound_effect(client: SonyMdrClient) -> dict[str, Any]:
    reply = _read(client, b"\x56\x30", 0x57, timeout=1.5)
    return {"raw": _hex(reply)}


def query_ult_assign(client: SonyMdrClient) -> dict[str, Any]:
    reply = _read(client, b"\x56\x40", 0x57, timeout=1.5)
    return {"raw": _hex(reply)}


def query_nc_optimizer(client: SonyMdrClient, subtype: int) -> dict[str, Any]:
    reply = _read(client, bytes([0x86, subtype]), 0x87, timeout=1.5)
    return {"raw": _hex(reply)}


def query_caring_charge(client: SonyMdrClient) -> dict[str, Any]:
    reply = _read(client, b"\x26\x0C", 0x27, timeout=1.5)
    return {"raw": _hex(reply)}


def query_auto_standby(client: SonyMdrClient) -> dict[str, Any]:
    reply = _read(client, b"\x26\x00", 0x27, table=2, timeout=1.5)
    return {"raw": _hex(reply)}


def query_safe_listening(client: SonyMdrClient, subtype: int = 0x02) -> dict[str, Any]:
    """Table2 SAFE_LISTENING_GET_STATUS: 52 <subtype> -> 53 <subtype> ..."""
    reply = _read(client, bytes([0x52, subtype]), 0x53, table=2, timeout=2.0)
    return {
        "subtype": subtype,
        "raw": _hex(reply),
        "note": "听力保护/声暴露数据；XM6 返回 16 字节，具体字段未解码",
    }


def query_max_volume_limit(client: SonyMdrClient) -> dict[str, Any]:
    """Table2 SAFE_LISTENING_GET_PARAM 56 05 (max volume limit)."""
    reply = _read(client, b"\x56\x05", 0x57, table=2, timeout=1.5)
    return {"raw": _hex(reply)}


# ---------------------------------------------------------------------------
# Curated read-only run
# ---------------------------------------------------------------------------
def _capture(fn, *args, **kwargs) -> dict[str, Any]:
    try:
        value = fn(*args, **kwargs)
        return {"ok": True, "value": value}
    except Exception as exc:  # TimeoutError, ConnectionError, parse errors
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def probe_all(client: SonyMdrClient, include_unsupported: bool = False) -> dict[str, Any]:
    """Run one connection's worth of sequential GET probes."""
    result: dict[str, Any] = {
        "model": getattr(client, "device_name", ""),
        "capability": _capture(query_capability_info, client),
        "support_table1": _capture(query_support_functions, client, 1),
        "support_table2": _capture(query_support_functions, client, 2),
        "reads": {},
    }

    reads = {
        "auto_power_off_05": (query_auto_power_off, (client, 0x05)),
        "auto_power_off_04": (query_auto_power_off, (client, 0x04)),
        "bgm_mode_09": (query_bgm_mode, (client,)),
        "upmix_cinema_04": (query_upmix_cinema, (client,)),
        "quick_access_0D": (query_quick_access, (client,)),
        "head_gesture_0F": (query_head_gesture, (client,)),
        "voice_assistant_04": (query_voice_assistant, (client,)),
        "safe_listening_hbs2": (query_safe_listening, (client,)),
        "max_volume_limit": (query_max_volume_limit, (client,)),
        "wearing_status_t2": (query_wearing_status, (client,)),
        "assignable_03_raw": (query_assignable_raw, (client,)),
    }
    for name, (fn, args) in reads.items():
        result["reads"][name] = _capture(fn, *args)
        time.sleep(0.25)

    if include_unsupported:
        extras = {
            "sound_effect_30": (query_sound_effect, (client,)),
            "ult_assign_40": (query_ult_assign, (client,)),
            "nc_optimizer_00": (query_nc_optimizer, (client, 0x00)),
            "nc_optimizer_01": (query_nc_optimizer, (client, 0x01)),
            "nc_optimizer_02": (query_nc_optimizer, (client, 0x02)),
            "caring_charge_0C": (query_caring_charge, (client,)),
            "auto_standby_t2": (query_auto_standby, (client,)),
        }
        for name, (fn, args) in extras.items():
            result["reads"][name] = _capture(fn, *args)
            time.sleep(0.25)

    return result


def _pick_address(explicit: str | None) -> str:
    if explicit:
        return explicit
    devices = list_devices()
    for device in devices:
        if device.connected and device.is_sony_headphone:
            return device.address
    for device in devices:
        if device.is_sony_headphone:
            return device.address
    raise SystemExit("未找到已配对的 Sony 耳机；请用 --address 指定 MAC")


def _print_human(result: dict[str, Any]) -> None:
    print(f"设备: {result.get('model') or '(未命名)'}")
    cap = result.get("capability", {})
    if cap.get("ok"):
        print(f"能力信息: 版本={cap['value']['version']} 唯一ID={cap['value']['unique_id']}")
    else:
        print(f"能力信息: 失败 {cap.get('error')}")

    for key in ("support_table1", "support_table2"):
        item = result.get(key, {})
        if item.get("ok"):
            print(f"{key}: {len(item['value'])} 项")
        else:
            print(f"{key}: 失败 {item.get('error')}")

    print("\n只读探测:")
    for name, item in result.get("reads", {}).items():
        if item.get("ok"):
            print(f"  [OK] {name}: {json.dumps(item['value'], ensure_ascii=False)}")
        else:
            print(f"  [--] {name}: {item.get('error')}")

    t1 = result.get("support_table1", {})
    if t1.get("ok"):
        hidden = [x for x in t1["value"] if x["name"] in {
            "BGM_MODE_SMALL_MIDDLE_LARGE_AND_ERRORCODE",
            "UPMIX_CINEMA",
            "LISTENING_OPTION",
            "WEARING_STATUS_CHECKER",
            "AUTO_POWER_OFF_WITH_WEARING_DETECTION",
            "HEAD_GESTURE_ON_OFF_TRAINING",
            "QUICK_ACCESS",
            "ASSIGNABLE_SETTING",
            "AUTO_VOLUME",
            "CARING_CHARGE",
        }]
        if hidden:
            print("\n能力表中与隐藏功能相关的项:")
            for x in hidden:
                print(f"  0x{x['byte']:02X} {x['name']} value=0x{x['value']:02X}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sony Tandem v2 只读能力探测")
    parser.add_argument("--address", help="蓝牙 MAC；缺省自动选中已连接的 Sony 耳机")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument(
        "--include-unsupported",
        action="store_true",
        help="额外探测 XM6 未声明的 ULT/NC优化器/充电上限/自动待机（全部只读）",
    )
    args = parser.parse_args(argv)

    address = _pick_address(args.address)
    client = SonyMdrClient()
    try:
        client.connect(address)
        result = probe_all(client, include_unsupported=args.include_unsupported)
        result["address"] = address
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            _print_human(result)
        return 0
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())


# ---------------------------------------------------------------------------
# Extra verified write/read helpers (appended; not part of probe_all).
# ---------------------------------------------------------------------------


def query_multipoint_devices(client: SonyMdrClient) -> dict[str, Any]:
    """Table 2 pairing list: 36 00 -> 37 00 <count> {mac,name,codec}*.

    Live capture format per device:
      [mac:17 ASCII "AC:F2:..."][flags:1][nameLen:1][name:utf8][codec:1]
    """
    reply = _read(client, b"\x36\x00", 0x37, table=2, timeout=2.0)
    if len(reply) < 3 or reply[0] != 0x37:
        raise ReadOnlyProbeError(f"多点列表回复格式错误：{_hex(reply)}")
    count = reply[2]
    # Live capture per device: [mac:17 ASCII][flags:1][nameLen:1][name:utf8][codec:1]
    devices = []
    i = 3
    for _ in range(count):
        if i + 17 > len(reply):
            break
        mac = reply[i : i + 17].decode("ascii", "replace")
        i += 17
        flags = reply[i] if i < len(reply) else 0
        i += 1
        nlen = reply[i] if i < len(reply) else 0
        i += 1
        name = ""
        if nlen and i + nlen <= len(reply):
            name = reply[i : i + nlen].decode("utf-8", "replace")
            i += nlen
        codec = reply[i] if i < len(reply) else 0
        i += 1
        devices.append({"mac": mac, "名称": name, "flags": flags, "codec": codec})
    return {"数量": count, "设备": devices, "原始": _hex(reply)}


def query_upmix_cinema_mode(client: SonyMdrClient) -> dict[str, Any]:
    """AUDIO UPMIX_CINEMA param: E6 04 -> E7 04 <mode>."""
    reply = _read(client, b"\xE6\x04", 0xE7, timeout=2.0)
    if len(reply) < 3 or reply[0] != 0xE7 or reply[1] != 0x04:
        raise ReadOnlyProbeError(f"上混回复格式错误：{_hex(reply)}")
    names = {0: "关闭", 1: "影院", 2: "音乐", 4: "标准", 5: "语音"}
    return {"模式代码": reply[2], "模式": names.get(reply[2], f"0x{reply[2]:02X}")}


def set_upmix_cinema_mode(client: SonyMdrClient, mode: int) -> dict[str, Any]:
    """E8 04 <mode>; then read back.  Verified on XM6 (0→1→0)."""
    client.command(bytes([0xE8, 0x04, int(mode) & 0xFF]), {0xE7, 0xE9}, timeout=2.0)
    return query_upmix_cinema_mode(client)


def query_eq_capability(client: SonyMdrClient) -> dict[str, Any]:
    """50 00 -> 51 00 <count> <steps> <min> <max> [presets...]."""
    reply = _read(client, b"\x50\x00", 0x51, timeout=2.0)
    if len(reply) < 6 or reply[0] != 0x51:
        raise ReadOnlyProbeError(f"EQ 能力格式不符：{_hex(reply)}")
    presets = [f"0x{reply[i]:02X}" for i in range(6, len(reply) - 1, 2)]
    return {
        "段数": reply[2],
        "步数": reply[3],
        "预设": presets,
        "原始": _hex(reply),
    }


def query_wearing_status_live(client: SonyMdrClient) -> dict[str, Any]:
    """Table1 SYSTEM F0 06 -> F1 06 <code> (real-time wearing detector)."""
    reply = _read(client, b"\xF0\x06", 0xF1, timeout=2.0)
    if len(reply) < 3 or reply[0] != 0xF1 or reply[1] != 0x06:
        raise ReadOnlyProbeError(f"佩戴状态格式错误：{_hex(reply)}")
    names = {0: "正常佩戴", 1: "异常", 2: "左耳未佩戴", 3: "右耳未佩戴", 4: "双耳未佩戴"}
    code = reply[2]
    return {"代码": code, "状态": names.get(code, "未知"), "原始": _hex(reply)}


def query_quick_access_capability(client: SonyMdrClient) -> dict[str, Any]:
    """SYSTEM F0 0D -> F1 0D ... quick-access key capability."""
    reply = _read(client, b"\xF0\x0D", 0xF1, timeout=2.0)
    if len(reply) < 3 or reply[0] != 0xF1 or reply[1] != 0x0D:
        raise ReadOnlyProbeError(f"快速访问格式错误：{_hex(reply)}")
    return {"原始": _hex(reply)}
