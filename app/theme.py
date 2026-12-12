"""Theme tokens, system-dark detection and persisted preferences.

Every painted surface reads ``THEME.theme`` at paint time, so switching
light/dark needs no widget reconstruction - only a stylesheet refresh and a
repaint.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, Signal

RGB = tuple[int, int, int, int]


@dataclass(frozen=True)
class Theme:
    name: str
    bg: str
    bg_alpha: int
    ink: str
    muted: str
    blue: str
    blue_dark: str
    accent_soft: RGB
    border: str
    glass: RGB
    glass_selected: RGB
    sheen: RGB
    rim_top: RGB
    rim_bottom: RGB
    shadow: RGB
    blobs: tuple[RGB, RGB, RGB, RGB]
    streak: RGB
    dot: RGB
    pill_bg: str
    pill_text: str
    control: str
    control_hover: str
    control_press: str
    control_border: str
    field: str
    groove: str
    handle: str
    log_bg: str
    log_text: str
    spotlight: RGB
    floor: RGB


LIGHT = Theme(
    name="light",
    bg="#F1F5FB", bg_alpha=214,
    ink="#15202D", muted="#69788C",
    blue="#1677FF", blue_dark="#0A5FD6",
    accent_soft=(22, 119, 255, 28),
    border="#D8E1EC",
    glass=(255, 255, 255, 122),
    glass_selected=(226, 240, 255, 196),
    sheen=(255, 255, 255, 120),
    rim_top=(255, 255, 255, 235),
    rim_bottom=(108, 150, 198, 92),
    shadow=(36, 58, 92, 26),
    blobs=((120, 178, 255, 165), (132, 226, 206, 140), (192, 172, 255, 130), (255, 198, 178, 96)),
    streak=(255, 255, 255, 86),
    dot=(96, 132, 178, 44),
    pill_bg="#DFF5EC", pill_text="#0F7F66",
    control="rgba(255,255,255,150)", control_hover="rgba(255,255,255,215)",
    control_press="rgba(232,240,250,235)", control_border="rgba(255,255,255,190)",
    field="rgba(255,255,255,170)", groove="#D9E3EF", handle="#FFFFFF",
    log_bg="rgba(255,255,255,120)", log_text="#5E6D82",
    spotlight=(255, 255, 255, 225), floor=(28, 52, 84, 30),
)

DARK = Theme(
    name="dark",
    bg="#080C13", bg_alpha=196,
    ink="#E8EEF7", muted="#8796AB",
    blue="#4C9DFF", blue_dark="#2A7BE6",
    accent_soft=(76, 157, 255, 42),
    border="#263245",
    glass=(255, 255, 255, 24),
    glass_selected=(76, 157, 255, 52),
    sheen=(255, 255, 255, 34),
    rim_top=(255, 255, 255, 84),
    rim_bottom=(0, 0, 0, 130),
    shadow=(0, 0, 0, 86),
    blobs=((36, 96, 214, 168), (16, 150, 136, 124), (120, 74, 214, 132), (206, 92, 128, 74)),
    streak=(255, 255, 255, 24),
    dot=(255, 255, 255, 16),
    pill_bg="#10332C", pill_text="#4FD1B0",
    control="rgba(255,255,255,20)", control_hover="rgba(255,255,255,38)",
    control_press="rgba(255,255,255,54)", control_border="rgba(255,255,255,36)",
    field="rgba(255,255,255,16)", groove="#2A3547", handle="#EAF1FA",
    log_bg="rgba(0,0,0,90)", log_text="#8B9AB0",
    spotlight=(150, 196, 255, 62), floor=(0, 0, 0, 110),
)

PALETTES = {"light": LIGHT, "dark": DARK}

_PILL_STATES = {
    "light": {"busy": ("#FFF3D1", "#8A5A00"), "ok": ("#DFF5EC", "#0F7F66"),
              "error": ("#FDE7E7", "#B42318")},
    "dark": {"busy": ("#3A2E12", "#F2C46B"), "ok": ("#10332C", "#4FD1B0"),
             "error": ("#3B1717", "#FF8A80")},
}


def pill_colors(state: str) -> tuple[str, str] | None:
    """Background/foreground for a status pill; ``idle`` falls back to QSS."""
    return _PILL_STATES[THEME.theme.name].get(state)


def settings_path() -> Path:
    root = os.environ.get("APPDATA") or str(Path.home())
    return Path(root) / "SoundConnect" / "settings.json"


def load_settings() -> dict:
    try:
        return json.loads(settings_path().read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_settings(data: dict) -> None:
    try:
        path = settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def system_prefers_dark() -> bool:
    """Read Windows' app theme; failures fall back to light."""
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return int(value) == 0
    except Exception:
        return False


class ThemeManager(QObject):
    """mode is one of system / light / dark; ``theme`` resolves it live."""

    changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.mode = str(load_settings().get("theme", "system"))
        if self.mode not in ("system", "light", "dark"):
            self.mode = "system"

    @property
    def dark(self) -> bool:
        if self.mode == "system":
            return system_prefers_dark()
        return self.mode == "dark"

    @property
    def theme(self) -> Theme:
        return DARK if self.dark else LIGHT

    def set_mode(self, mode: str) -> None:
        if mode not in ("system", "light", "dark"):
            return
        self.mode = mode
        data = load_settings()
        data["theme"] = mode
        save_settings(data)
        self.changed.emit()

    def cycle(self) -> str:
        order = ("system", "dark", "light")
        nxt = order[(order.index(self.mode) + 1) % len(order)]
        self.set_mode(nxt)
        return nxt

    def label(self) -> str:
        return {"system": "跟随系统", "dark": "深色", "light": "浅色"}[self.mode]


THEME = ThemeManager()


def rgba(value: RGB, alpha: int | None = None) -> str:
    r, g, b, a = value
    return f"rgba({r},{g},{b},{a if alpha is None else alpha})"


def stylesheet(t: Theme) -> str:
    return f"""
* {{ font-family: 'Segoe UI Variable Text', 'Segoe UI', 'Microsoft YaHei UI'; color: {t.ink}; }}
QWidget {{ outline: none; }}
QWidget#AppRoot {{ background: transparent; }}
QLabel {{ background: transparent; }}
QLabel#Muted {{ color: {t.muted}; font-size: 12.5px; }}
QLabel#BodyStrong {{ font-size: 13.5px; font-weight: 600; }}
QLabel#CardTitle {{ font-size: 16.5px; font-weight: 650; }}
QLabel#PageTitle {{ font-size: 27px; font-weight: 700; letter-spacing: -.4px; }}
QLabel#HeroTitle {{ font-family: 'Segoe UI Variable Display', 'Segoe UI'; font-size: 30px;
    font-weight: 700; letter-spacing: -.6px; }}
QLabel#BrandName {{ font-size: 17px; font-weight: 700; }}
QLabel#LevelValue {{ font-family: 'Segoe UI Variable Display', 'Segoe UI'; font-size: 30px;
    font-weight: 600; color: {t.blue}; }}
QLabel#Eyebrow {{ color: {t.blue}; font-size: 11px; font-weight: 700; letter-spacing: 1.5px; }}
QLabel#Pill {{ background: {t.pill_bg}; color: {t.pill_text}; border-radius: 10px; padding: 4px 10px;
    font-size: 11.5px; font-weight: 600; }}
QPushButton {{ background: {t.control}; border: 1px solid {t.control_border}; border-radius: 11px;
    padding: 9px 15px; font-size: 12.5px; font-weight: 600; }}
QPushButton:hover {{ background: {t.control_hover}; }}
QPushButton:pressed {{ background: {t.control_press}; }}
QPushButton:disabled {{ color: {t.muted}; background: {t.control}; }}
QPushButton#Primary {{ background: {t.blue}; color: #FFFFFF; border: 1px solid {t.blue_dark}; }}
QPushButton#Primary:hover {{ background: {t.blue_dark}; }}
QPushButton#Primary:pressed {{ background: {t.blue_dark}; }}
QPushButton#Ghost {{ background: transparent; border: 1px solid transparent; color: {t.muted};
    text-align: left; padding: 8px 10px; }}
QPushButton#Ghost:hover {{ background: {t.control_hover}; color: {t.ink}; }}
QPushButton#Nav {{ background: transparent; border: 1px solid transparent; border-radius: 12px;
    text-align: left; padding: 10px 14px; color: {t.muted}; font-size: 13px; font-weight: 500; }}
QPushButton#Nav:hover {{ background: {t.control_hover}; color: {t.ink}; }}
QPushButton#Nav:checked {{ background: {rgba(t.glass_selected)}; border: 1px solid {t.control_border};
    color: {t.blue}; font-weight: 650; }}
QPushButton#LiquidNav {{ background: transparent; border: none; border-radius: 0; padding: 0;
    color: transparent; }}
QPushButton#LiquidNav:hover, QPushButton#LiquidNav:pressed, QPushButton#LiquidNav:checked,
QPushButton#LiquidNav:disabled {{ background: transparent; border: none; }}
QPushButton#ThemeChip {{ background: transparent; border: 1px solid transparent; border-radius: 9px;
    padding: 5px 6px; color: {t.muted}; font-size: 11.5px; font-weight: 600; }}
QPushButton#ThemeChip:hover {{ background: {t.control_hover}; color: {t.ink}; }}
QPushButton#ThemeChip:checked {{ background: {rgba(t.glass_selected)}; border: 1px solid {t.control_border};
    color: {t.blue}; }}
QComboBox {{ background: {t.field}; border: 1px solid {t.border}; border-radius: 11px;
    padding: 8px 12px; min-height: 20px; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox QAbstractItemView {{ background: {t.field}; border: 1px solid {t.border};
    selection-background-color: {rgba(t.accent_soft)}; selection-color: {t.ink}; padding: 5px; }}
QSlider::groove:horizontal {{ height: 6px; background: {t.groove}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {t.blue}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {t.handle}; border: 1px solid {t.border}; width: 18px;
    height: 18px; margin: -7px 0; border-radius: 9px; }}
QSlider::groove:vertical {{ width: 6px; background: {t.groove}; border-radius: 3px; }}
QSlider::sub-page:vertical {{ background: {t.blue}; border-radius: 3px; }}
QSlider::handle:vertical {{ background: {t.handle}; border: 1px solid {t.border}; width: 18px;
    height: 18px; margin: 0 -7px; border-radius: 9px; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 7px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t.border}; border-radius: 3px; min-height: 32px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QTextEdit {{ background: {t.log_bg}; border: 1px solid {t.border}; border-radius: 11px; padding: 10px;
    color: {t.log_text}; font: 11px Consolas; selection-background-color: {rgba(t.accent_soft)}; }}
QToolTip {{ background: {t.ink}; color: {t.bg}; border: none; padding: 5px; }}
"""
