"""Sound Connect for Windows - entry point.

GUI :  python main.py
CLI :  python main.py --cli [--address AA:BB:..] [--json]
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _run_cli(argv: list[str]) -> int:
    _ensure_console()
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    from app import sony_mdr
    from app.discover import list_devices

    parser = argparse.ArgumentParser(prog="soundconnect")
    parser.add_argument("--cli", action="store_true")
    parser.add_argument("--address", help="蓝牙 MAC，缺省时自动选已连接的 Sony 耳机")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    parser.add_argument("--set-mode", choices=["nc", "ambient", "off"])
    parser.add_argument("--level", type=int, help="环境音强度 1-20")
    parser.add_argument("--eq-preset", help="等化器预设，如 0xA1")
    args = parser.parse_args(argv)

    address = args.address
    if not address:
        devices = list_devices()
        target = next(
            (d for d in devices if d.connected and d.is_sony_headphone), None
        ) or next((d for d in devices if d.connected), None)
        if target is None:
            print("未找到已连接的蓝牙设备，请先配对并在 Windows 中连接耳机")
            return 2
        address = target.address

    client = sony_mdr.SonyMdrClient()
    try:
        client.connect(address)
    except Exception as exc:
        print(f"连接失败: {exc}")
        return 3

    try:
        payload: dict[str, object] = {
            "address": address,
            "model": client.device_name,
            "protocol": client.protocol_reply.hex(" "),
        }
        battery = client.get_battery()
        payload["battery"] = {
            "level": battery.level,
            "charging": battery.charging,
            "status": battery.charging_text,
        }

        if args.set_mode:
            noise = client.get_noise()
            mode = {"nc": 0, "ambient": 1}.get(args.set_mode, noise.mode)
            level = args.level if args.level is not None else max(1, noise.level)
            client.set_noise(
                mode=mode,
                level=level,
                voice=noise.voice,
                auto_ambient=noise.auto_ambient,
                sensitivity=noise.sensitivity,
                on=0 if args.set_mode == "off" else 1,
                subtype=noise.subtype,
            )

        if args.eq_preset:
            client.set_eq_preset(int(args.eq_preset, 0))

        noise = client.get_noise()
        eq = client.get_eq()
        payload["noise"] = {
            "state": noise.label,
            "on": bool(noise.total_on),
            "mode": noise.mode,
            "voice": bool(noise.voice),
            "level": noise.level,
            "auto_ambient": bool(noise.auto_ambient),
            "sensitivity": noise.sensitivity,
            "subtype": noise.subtype,
        }
        payload["eq"] = {
            "preset": f"0x{eq.preset:02X}",
            "bands": eq.bands,
        }

        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(f"{payload['model']}  {address}")
            print(f"协议     {payload['protocol']}")
            print(
                f"电量     {battery.level}%  {battery.charging_text}"
            )
            print(
                f"降噪     {noise.label}  强度 {noise.level}"
                + ("  专注人声" if noise.voice else "")
                + ("  自动" if noise.auto_ambient else "")
            )
            print(f"等化器   0x{eq.preset:02X}  {eq.bands}")
        return 0
    finally:
        client.close()


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--cli":
        return _run_cli(sys.argv[1:])
    from app.ui import main as gui_main

    return gui_main()


def _ensure_console() -> None:
    """Windowed builds have no stdout; attach to the launching console."""
    if sys.stdout is not None:
        return
    try:
        import ctypes

        ATTACH_PARENT_PROCESS = -1
        if ctypes.windll.kernel32.AttachConsole(ATTACH_PARENT_PROCESS):
            sys.stdout = open("CONOUT$", "w", encoding="utf-8", errors="replace")
            sys.stderr = open("CONOUT$", "w", encoding="utf-8", errors="replace")
    except Exception:
        pass


if __name__ == "__main__":
    raise SystemExit(main())
