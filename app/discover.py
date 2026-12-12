"""Enumerate paired / connected Bluetooth Classic devices via BluetoothAPIs."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
from dataclasses import dataclass
from typing import List


class BLUETOOTH_ADDRESS(ctypes.Structure):
    _fields_ = [("ullLong", ctypes.c_ulonglong)]


class SYSTEMTIME(ctypes.Structure):
    _fields_ = [
        ("wYear", wt.WORD),
        ("wMonth", wt.WORD),
        ("wDayOfWeek", wt.WORD),
        ("wDay", wt.WORD),
        ("wHour", wt.WORD),
        ("wMinute", wt.WORD),
        ("wSecond", wt.WORD),
        ("wMilliseconds", wt.WORD),
    ]


class BLUETOOTH_DEVICE_INFO(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("Address", BLUETOOTH_ADDRESS),
        ("ulClassofDevice", wt.ULONG),
        ("fConnected", wt.BOOL),
        ("fRemembered", wt.BOOL),
        ("fAuthenticated", wt.BOOL),
        ("stLastSeen", SYSTEMTIME),
        ("stLastUsed", SYSTEMTIME),
        ("szName", wt.WCHAR * 248),
    ]


class BLUETOOTH_DEVICE_SEARCH_PARAMS(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("fReturnAuthenticated", wt.BOOL),
        ("fReturnRemembered", wt.BOOL),
        ("fReturnUnknown", wt.BOOL),
        ("fReturnConnected", wt.BOOL),
        ("fIssueInquiry", wt.BOOL),
        ("cTimeoutMultiplier", ctypes.c_ubyte),
        ("hRadio", wt.HANDLE),
    ]


class BLUETOOTH_FIND_RADIO_PARAMS(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD)]


@dataclass
class BtDevice:
    name: str
    address: str
    connected: bool
    paired: bool
    cod: int

    @property
    def is_sony_headphone(self) -> bool:
        n = self.name.upper()
        return any(k in n for k in ("WH-1000", "WF-1000", "WH-CH", "WF-CH", "WI-1000",
                                    "MDR-", "WH-XB", "WF-XB", "ULT WEAR", "PULSE", "LINKBUDS"))


def _fmt_address(value: int) -> str:
    raw = value.to_bytes(8, "little")[:6]
    return ":".join(f"{b:02X}" for b in reversed(raw))


def list_devices(include_unknown: bool = True) -> List[BtDevice]:
    bthprops = ctypes.WinDLL("bthprops.cpl")
    bthprops.BluetoothFindFirstDevice.argtypes = [
        ctypes.POINTER(BLUETOOTH_DEVICE_SEARCH_PARAMS),
        ctypes.POINTER(BLUETOOTH_DEVICE_INFO),
    ]
    bthprops.BluetoothFindFirstDevice.restype = wt.HANDLE
    bthprops.BluetoothFindNextDevice.argtypes = [
        wt.HANDLE,
        ctypes.POINTER(BLUETOOTH_DEVICE_INFO),
    ]
    bthprops.BluetoothFindNextDevice.restype = wt.BOOL
    bthprops.BluetoothFindDeviceClose.argtypes = [wt.HANDLE]
    bthprops.BluetoothFindDeviceClose.restype = wt.BOOL

    radio_params = BLUETOOTH_FIND_RADIO_PARAMS(ctypes.sizeof(BLUETOOTH_FIND_RADIO_PARAMS))
    radio = wt.HANDLE()
    bthprops.BluetoothFindFirstRadio.argtypes = [
        ctypes.POINTER(BLUETOOTH_FIND_RADIO_PARAMS),
        ctypes.POINTER(wt.HANDLE),
    ]
    bthprops.BluetoothFindFirstRadio.restype = wt.HANDLE
    bthprops.BluetoothFindNextRadio.argtypes = [wt.HANDLE, ctypes.POINTER(wt.HANDLE)]
    bthprops.BluetoothFindNextRadio.restype = wt.BOOL
    bthprops.BluetoothFindRadioClose.argtypes = [wt.HANDLE]
    bthprops.BluetoothFindRadioClose.restype = wt.BOOL
    find_radio = bthprops.BluetoothFindFirstRadio(
        ctypes.byref(radio_params), ctypes.byref(radio)
    )

    results: List[BtDevice] = []
    if not find_radio:
        return results

    try:
        while True:
            params = BLUETOOTH_DEVICE_SEARCH_PARAMS()
            params.dwSize = ctypes.sizeof(BLUETOOTH_DEVICE_SEARCH_PARAMS)
            params.fReturnAuthenticated = True
            params.fReturnRemembered = True
            params.fReturnConnected = True
            params.fReturnUnknown = bool(include_unknown)
            params.fIssueInquiry = False
            params.cTimeoutMultiplier = 2
            params.hRadio = radio

            info = BLUETOOTH_DEVICE_INFO()
            info.dwSize = ctypes.sizeof(BLUETOOTH_DEVICE_INFO)
            handle = bthprops.BluetoothFindFirstDevice(
                ctypes.byref(params), ctypes.byref(info)
            )
            if not handle:
                break
            try:
                while True:
                    name = info.szName or ""
                    if name.strip():
                        results.append(
                            BtDevice(
                                name=name.strip(),
                                address=_fmt_address(info.Address.ullLong),
                                connected=bool(info.fConnected),
                                paired=bool(info.fRemembered),
                                cod=info.ulClassofDevice,
                            )
                        )
                    if not bthprops.BluetoothFindNextDevice(
                        handle, ctypes.byref(info)
                    ):
                        break
            finally:
                bthprops.BluetoothFindDeviceClose(handle)
            if not bthprops.BluetoothFindNextRadio(
                find_radio, ctypes.byref(radio)
            ):
                break
    finally:
        try:
            bthprops.BluetoothFindRadioClose(find_radio)
        except Exception:
            pass

    unique = {}
    for dev in results:
        unique[dev.address] = dev
    return sorted(unique.values(), key=lambda d: (not d.connected, not d.is_sony_headphone, d.name))
