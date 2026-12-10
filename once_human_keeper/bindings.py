"""Bindings, settings migration and key-name helpers for Once Human AFK Keeper."""

import json
import os
import re
import shutil
from dataclasses import dataclass, field

SLOT_ORDER = ("slot1", "slot2", "slot3", "slot4")
DEFAULT_GAP = 20.0
DEFAULT_MODE = "cycle"
DEFAULT_BACKGROUND_METHOD = "silent"
BACKGROUND_METHODS = ("silent", "focus_flash")


def settings_path():
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(project_root, "settings.json")
MODIFIER_VKS = {
    0x10,
    0x11,
    0x12,
    0x5B,
    0x5C,
    0xA0,
    0xA1,
    0xA2,
    0xA3,
    0xA4,
    0xA5,
}
MODIFIER_KEYSYMS = {
    "Shift_L",
    "Shift_R",
    "Control_L",
    "Control_R",
    "Alt_L",
    "Alt_R",
    "Meta_L",
    "Meta_R",
    "Super_L",
    "Super_R",
    "Caps_Lock",
    "Num_Lock",
    "Scroll_Lock",
    "Win_L",
    "Win_R",
}
SPECIAL_KEYSYMS = {
    "space": 0x20,
    "Return": 0x0D,
    "KP_Enter": 0x0D,
    "Tab": 0x09,
    "Escape": 0x1B,
    "BackSpace": 0x08,
    "Delete": 0x2E,
    "Insert": 0x2D,
    "Home": 0x24,
    "End": 0x23,
    "Prior": 0x21,
    "Next": 0x22,
    "Left": 0x25,
    "Up": 0x26,
    "Right": 0x27,
    "Down": 0x28,
    "Pause": 0x13,
    "Print": 0x2C,
    "Scroll_Lock": 0x91,
    "Num_Lock": 0x90,
    "minus": 0xBD,
    "equal": 0xBB,
    "bracketleft": 0xDB,
    "bracketright": 0xDD,
    "backslash": 0xDC,
    "semicolon": 0xBA,
    "apostrophe": 0xDE,
    "comma": 0xBC,
    "period": 0xBE,
    "slash": 0xBF,
    "grave": 0xC0,
}
SPECIAL_VK_NAMES = {
    0x08: "Backspace",
    0x09: "Tab",
    0x0D: "Enter",
    0x13: "Pause",
    0x1B: "Esc",
    0x20: "Space",
    0x21: "PageUp",
    0x22: "PageDown",
    0x23: "End",
    0x24: "Home",
    0x25: "Left",
    0x26: "Up",
    0x27: "Right",
    0x28: "Down",
    0x2C: "PrintScreen",
    0x2D: "Insert",
    0x2E: "Delete",
    0x5D: "Menu",
    0x6A: "Num *",
    0x6B: "Num +",
    0x6D: "Num -",
    0x6E: "Num .",
    0x6F: "Num /",
    0x90: "NumLock",
    0x91: "ScrollLock",
    0xBA: ";",
    0xBB: "=",
    0xBC: ",",
    0xBD: "-",
    0xBE: ".",
    0xBF: "/",
    0xC0: "`",
    0xDB: "[",
    0xDC: "\\",
    0xDD: "]",
    0xDE: "'",
}


@dataclass
class Binding:
    slot: str
    kind: str
    enabled: bool = True
    button: str = "left"
    vk: int = 0
    name: str = ""

    def label(self):
        if self.kind == "mouse":
            return {
                "left": "Left Click",
                "right": "Right Click",
                "middle": "Middle Click",
            }.get(self.button, "Left Click")
        if self.name:
            return "Key " + self.name
        if self.vk:
            return "Key " + vk_display_name(self.vk)
        return "Key"

    def to_dict(self):
        if self.kind == "mouse":
            return {"kind": "mouse", "button": self.button, "enabled": bool(self.enabled)}
        return {
            "kind": "key",
            "vk": int(self.vk),
            "name": self.name,
            "enabled": bool(self.enabled),
        }


@dataclass
class Settings:
    bindings: dict = field(default_factory=dict)
    mode: str = DEFAULT_MODE
    gap: float = DEFAULT_GAP
    jitter: bool = True
    background_enabled: bool = True
    background_method: str = DEFAULT_BACKGROUND_METHOD

    def enabled_bindings(self):
        return [self.bindings[slot] for slot in SLOT_ORDER if self.bindings[slot].enabled]

    def enabled_key_bindings(self):
        return [item for item in self.enabled_bindings() if item.kind == "key"]

    def has_key_binding(self):
        return bool(self.enabled_key_bindings())


def default_bindings():
    return {
        "slot1": Binding("slot1", "mouse", enabled=False, button="left"),
        "slot2": Binding("slot2", "mouse", enabled=False, button="right"),
        "slot3": Binding("slot3", "key", enabled=True, vk=0x58, name="X"),
        "slot4": Binding("slot4", "key", enabled=False, vk=0x43, name="C"),
    }


def default_settings():
    return Settings(
        bindings=default_bindings(),
        mode=DEFAULT_MODE,
        gap=DEFAULT_GAP,
        jitter=True,
        background_enabled=True,
        background_method=DEFAULT_BACKGROUND_METHOD,
    )


def valid_vk(vk):
    return isinstance(vk, int) and 1 <= vk <= 254 and vk not in MODIFIER_VKS


def vk_display_name(vk):
    try:
        vk = int(vk)
    except (TypeError, ValueError):
        return "?"
    if 0x30 <= vk <= 0x39:
        return chr(vk)
    if 0x41 <= vk <= 0x5A:
        return chr(vk)
    if 0x60 <= vk <= 0x69:
        return "Num " + str(vk - 0x60)
    if 0x70 <= vk <= 0x87:
        return "F" + str(vk - 0x70 + 1)
    return SPECIAL_VK_NAMES.get(vk, "VK {:02X}".format(vk))


def key_from_tk_event(event):
    keysym = getattr(event, "keysym", "") or ""
    keycode = int(getattr(event, "keycode", 0) or 0)
    if keysym in MODIFIER_KEYSYMS:
        return None
    if keysym in SPECIAL_KEYSYMS:
        vk = SPECIAL_KEYSYMS[keysym]
        return vk, vk_display_name(vk)
    match = re.fullmatch(r"F([1-9]|1[0-9]|2[0-4])", keysym)
    if match:
        vk = 0x70 + int(match.group(1)) - 1
        return vk, "F" + match.group(1)
    if len(keysym) == 1 and keysym.isalnum():
        vk = ord(keysym.upper())
        if valid_vk(vk):
            return vk, keysym.upper()
    if keycode and valid_vk(keycode):
        return keycode, vk_display_name(keycode)
    return None


def _coerce_binding(slot, data, fallback):
    if not isinstance(data, dict):
        data = {}
    kind = data.get("kind")
    enabled = bool(data.get("enabled", fallback.enabled))
    if kind == "mouse":
        button = data.get("button", fallback.button)
        if button not in ("left", "right", "middle"):
            button = fallback.button if fallback.kind == "mouse" else "left"
        return Binding(slot, "mouse", enabled=enabled, button=button)
    if kind == "key":
        try:
            vk = int(data.get("vk", fallback.vk))
        except (TypeError, ValueError):
            vk = fallback.vk
        if not valid_vk(vk):
            vk = fallback.vk
        name = str(data.get("name") or vk_display_name(vk))
        return Binding(slot, "key", enabled=enabled, vk=vk, name=name)
    return Binding(
        slot,
        fallback.kind,
        enabled=enabled,
        button=fallback.button,
        vk=fallback.vk,
        name=fallback.name,
    )


def _background_from_data(data, default):
    background = data.get("background", None)
    if isinstance(background, dict):
        enabled = bool(background.get("enabled", default.background_enabled))
        method = background.get("method", default.background_method)
        if method not in BACKGROUND_METHODS:
            method = default.background_method
        return enabled, method
    if isinstance(background, bool):
        return background, default.background_method
    return default.background_enabled, default.background_method


def settings_from_dict(data):
    defaults = default_settings()
    if not isinstance(data, dict):
        return defaults
    if isinstance(data.get("bindings"), dict):
        bindings = {}
        for slot in SLOT_ORDER:
            fallback = defaults.bindings[slot]
            bindings[slot] = _coerce_binding(slot, data["bindings"].get(slot), fallback)
        mode = data.get("mode", defaults.mode)
        if mode not in ("cycle", "gap"):
            mode = defaults.mode
        try:
            gap = float(data.get("gap", defaults.gap))
        except (TypeError, ValueError):
            gap = defaults.gap
        if not 5.0 <= gap <= 60.0:
            gap = defaults.gap
        jitter = bool(data.get("jitter", defaults.jitter))
        enabled, method = _background_from_data(data, defaults)
        return Settings(
            bindings=bindings,
            mode=mode,
            gap=gap,
            jitter=jitter,
            background_enabled=enabled,
            background_method=method,
        )

    migrated = default_settings()
    actions = data.get("actions", {})
    if not isinstance(actions, dict):
        actions = {}
    migrated.bindings["slot1"].enabled = bool(actions.get("left", False))
    migrated.bindings["slot2"].enabled = bool(actions.get("right", False))
    migrated.bindings["slot3"].enabled = bool(actions.get("x", True))
    migrated.bindings["slot4"].enabled = bool(actions.get("c", False))
    mode = data.get("mode", migrated.mode)
    if mode in ("cycle", "gap"):
        migrated.mode = mode
    try:
        gap = float(data.get("gap", migrated.gap))
        if 5.0 <= gap <= 60.0:
            migrated.gap = gap
    except (TypeError, ValueError):
        pass
    migrated.jitter = bool(data.get("jitter", migrated.jitter))
    enabled, method = _background_from_data(data, migrated)
    migrated.background_enabled = enabled
    migrated.background_method = method
    return migrated


def load_settings(path):
    defaults = default_settings()
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception:
        return defaults
    return settings_from_dict(data)


def _settings_to_dict(settings):
    return {
        "version": 2,
        "bindings": {slot: settings.bindings[slot].to_dict() for slot in SLOT_ORDER},
        "mode": settings.mode,
        "gap": float(settings.gap),
        "jitter": bool(settings.jitter),
        "background": {
            "enabled": bool(settings.background_enabled),
            "method": settings.background_method,
        },
    }


def save_settings(path, settings):
    directory = os.path.dirname(os.path.abspath(path))
    if directory and not os.path.isdir(directory):
        os.makedirs(directory, exist_ok=True)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as handle:
                existing = json.load(handle)
        except Exception:
            existing = None
        if isinstance(existing, dict) and "bindings" not in existing:
            backup = os.path.join(directory, "settings.v1.backup.json")
            if not os.path.exists(backup):
                try:
                    shutil.copy2(path, backup)
                except OSError:
                    pass
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(_settings_to_dict(settings), handle, indent=2)

