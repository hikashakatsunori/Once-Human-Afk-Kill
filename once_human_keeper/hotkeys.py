"""Global stop/show hotkeys with registered and polling fallbacks."""

import ctypes
import ctypes.wintypes as wt
import os
import threading
import time

from . import win32

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
VK_F8 = 0x77
VK_F9 = 0x78
VK_F10 = 0x79
VK_F12 = 0x7B

user32 = win32.user32
kernel32 = win32.kernel32


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wt.HWND),
        ("message", wt.UINT),
        ("wParam", wt.WPARAM),
        ("lParam", wt.LPARAM),
        ("time", wt.DWORD),
        ("pt", wt.POINT),
    ]


user32.RegisterHotKey.argtypes = (wt.HWND, ctypes.c_int, wt.UINT, wt.UINT)
user32.RegisterHotKey.restype = wt.BOOL
user32.UnregisterHotKey.argtypes = (wt.HWND, ctypes.c_int)
user32.UnregisterHotKey.restype = wt.BOOL
user32.GetMessageW.argtypes = (ctypes.POINTER(MSG), wt.HWND, wt.UINT, wt.UINT)
user32.GetMessageW.restype = ctypes.c_int
user32.PostThreadMessageW.argtypes = (wt.DWORD, wt.UINT, wt.WPARAM, wt.LPARAM)
user32.PostThreadMessageW.restype = wt.BOOL

HOTKEYS = (
    (1, MOD_CONTROL | MOD_ALT, VK_F8, "toggle", "Ctrl+Alt+F8 toggle"),
    (2, MOD_CONTROL | MOD_ALT, VK_F9, "stop", "Ctrl+Alt+F9 stop"),
    (3, MOD_CONTROL | MOD_ALT, VK_F10, "show", "Ctrl+Alt+F10 show window"),
    (
        4,
        MOD_CONTROL | MOD_ALT | MOD_SHIFT,
        VK_F12,
        "exit",
        "Ctrl+Alt+Shift+F12 emergency exit",
    ),
)


class HotkeyManager:
    def __init__(self, events, panic_event):
        self.events = events
        self.panic_event = panic_event
        self._stop_polling = threading.Event()
        self._thread = None
        self._thread_id = 0
        self._ready = threading.Event()
        self._registered = []

    def start(self):
        self._thread = threading.Thread(
            target=self._registered_loop, daemon=True, name="registered-hotkeys"
        )
        self._thread.start()
        self._ready.wait(1.0)
        threading.Thread(
            target=self._polling_loop, daemon=True, name="polling-hotkeys"
        ).start()

    def stop(self):
        self._stop_polling.set()
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)

    def handle_action(self, action):
        if action == "toggle":
            self.events.put(("hotkey", "toggle"))
        elif action == "stop":
            self.panic_event.set()
            self.events.put(("hotkey", "stop"))
        elif action == "show":
            hwnd = win32.find_window_by_title(win32.APP_TITLE)
            if hwnd:
                win32.show_window(hwnd)
            self.events.put(("hotkey", "show"))
        elif action == "exit":
            self.panic_event.set()
            self.events.put(("hotkey", "stop"))
            time.sleep(0.1)
            os._exit(0)

    def _registered_loop(self):
        self._thread_id = kernel32.GetCurrentThreadId()
        self._ready.set()
        for hotkey_id, modifiers, vk, action, label in HOTKEYS:
            if user32.RegisterHotKey(None, hotkey_id, modifiers, vk):
                self._registered.append(hotkey_id)
                self.events.put(("log", "Hotkey ready: " + label + "."))
            else:
                self.events.put(
                    (
                        "log",
                        "Hotkey unavailable: "
                        + label
                        + " (another app may use it). Use the app buttons instead.",
                    )
                )
        if not self._registered:
            return
        message = MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message != WM_HOTKEY:
                continue
            for hotkey_id, _modifiers, _vk, action, _label in HOTKEYS:
                if int(message.wParam) == hotkey_id:
                    self.handle_action(action)
                    break
        for hotkey_id in self._registered:
            user32.UnregisterHotKey(None, hotkey_id)
        self._registered = []

    def _polling_loop(self):
        previous = {VK_F8: False, VK_F9: False}
        while not self._stop_polling.is_set():
            ctrl = bool(user32.GetAsyncKeyState(0x11) & 0x8000)
            alt = bool(user32.GetAsyncKeyState(0x12) & 0x8000)
            for vk, action in ((VK_F8, "toggle"), (VK_F9, "stop")):
                down = bool(user32.GetAsyncKeyState(vk) & 0x8000)
                if down and not previous[vk] and not ctrl and not alt:
                    self.handle_action(action)
                previous[vk] = down
            self._stop_polling.wait(0.05)

