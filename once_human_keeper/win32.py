"""Windows API layer for Once Human AFK Keeper.

This module owns all ctypes/Win32 interaction: input injection, targeted window
messages, window discovery, identity checks, focus management, elevation helpers
and single-instance helpers. It must not import Tk or application UI code.
"""

import ctypes
import ctypes.wintypes as wt
import os
import time
from dataclasses import dataclass

APP_TITLE = "Once Human AFK Keeper"
ERROR_ALREADY_EXISTS = 183
SW_SHOW = 5
SW_RESTORE = 9
SW_MINIMIZE = 6
GA_ROOT = 2
DWMWA_USE_IMMERSIVE_DARK_MODE = 20

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040

WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_RBUTTONDOWN = 0x0204
WM_RBUTTONUP = 0x0205
WM_MBUTTONDOWN = 0x0207
WM_MBUTTONUP = 0x0208
MK_LBUTTON = 0x0001
MK_RBUTTON = 0x0002
MK_MBUTTON = 0x0010

MOUSE_FLAGS = {
    "left": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP, WM_LBUTTONDOWN, WM_LBUTTONUP, MK_LBUTTON),
    "right": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP, WM_RBUTTONDOWN, WM_RBUTTONUP, MK_RBUTTON),
    "middle": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP, WM_MBUTTONDOWN, WM_MBUTTONUP, MK_MBUTTON),
}

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)

ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wt.LONG),
        ("dy", wt.LONG),
        ("mouseData", wt.DWORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wt.WORD),
        ("wScan", wt.WORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]


class INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wt.DWORD), ("u", INPUTUNION)]


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.UINT), ("dwTime", wt.DWORD)]


WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, ctypes.c_ssize_t)

user32.SendInput.argtypes = (wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
user32.SendInput.restype = wt.UINT
user32.MapVirtualKeyW.argtypes = (wt.UINT, wt.UINT)
user32.MapVirtualKeyW.restype = wt.UINT
user32.GetForegroundWindow.argtypes = ()
user32.GetForegroundWindow.restype = wt.HWND
user32.GetAsyncKeyState.argtypes = (ctypes.c_int,)
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.IsWindow.argtypes = (wt.HWND,)
user32.IsWindow.restype = wt.BOOL
user32.IsWindowVisible.argtypes = (wt.HWND,)
user32.IsWindowVisible.restype = wt.BOOL
user32.GetWindowTextLengthW.argtypes = (wt.HWND,)
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = (wt.HWND, wt.LPWSTR, ctypes.c_int)
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetWindowThreadProcessId.argtypes = (wt.HWND, ctypes.POINTER(wt.DWORD))
user32.GetWindowThreadProcessId.restype = wt.DWORD
user32.GetAncestor.argtypes = (wt.HWND, wt.UINT)
user32.GetAncestor.restype = wt.HWND
user32.EnumWindows.argtypes = (WNDENUMPROC, ctypes.c_ssize_t)
user32.EnumWindows.restype = wt.BOOL
user32.GetWindowRect.argtypes = (wt.HWND, ctypes.POINTER(wt.RECT))
user32.GetWindowRect.restype = wt.BOOL
user32.GetClientRect.argtypes = (wt.HWND, ctypes.POINTER(wt.RECT))
user32.GetClientRect.restype = wt.BOOL
user32.IsIconic.argtypes = (wt.HWND,)
user32.IsIconic.restype = wt.BOOL
user32.PostMessageW.argtypes = (wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
user32.PostMessageW.restype = wt.BOOL
user32.ShowWindow.argtypes = (wt.HWND, ctypes.c_int)
user32.ShowWindow.restype = wt.BOOL
user32.BringWindowToTop.argtypes = (wt.HWND,)
user32.BringWindowToTop.restype = wt.BOOL
user32.SetForegroundWindow.argtypes = (wt.HWND,)
user32.SetForegroundWindow.restype = wt.BOOL
user32.SetFocus.argtypes = (wt.HWND,)
user32.SetFocus.restype = wt.HWND
user32.SetActiveWindow.argtypes = (wt.HWND,)
user32.SetActiveWindow.restype = wt.HWND
user32.AttachThreadInput.argtypes = (wt.DWORD, wt.DWORD, wt.BOOL)
user32.AttachThreadInput.restype = wt.BOOL
user32.FindWindowW.argtypes = (wt.LPCWSTR, wt.LPCWSTR)
user32.FindWindowW.restype = wt.HWND
user32.GetLastInputInfo.argtypes = (ctypes.POINTER(LASTINPUTINFO),)
user32.GetLastInputInfo.restype = wt.BOOL
user32.SetWindowPos.argtypes = (
    wt.HWND,
    wt.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wt.UINT,
)
user32.SetWindowPos.restype = wt.BOOL
user32.MessageBoxW.argtypes = (wt.HWND, wt.LPCWSTR, wt.LPCWSTR, wt.UINT)
user32.MessageBoxW.restype = ctypes.c_int

kernel32.GetCurrentThreadId.argtypes = ()
kernel32.GetCurrentThreadId.restype = wt.DWORD
kernel32.OpenProcess.argtypes = (wt.DWORD, wt.BOOL, wt.DWORD)
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.CloseHandle.argtypes = (wt.HANDLE,)
kernel32.CloseHandle.restype = wt.BOOL
kernel32.QueryFullProcessImageNameW.argtypes = (
    wt.HANDLE,
    wt.DWORD,
    wt.LPWSTR,
    ctypes.POINTER(wt.DWORD),
)
kernel32.QueryFullProcessImageNameW.restype = wt.BOOL
kernel32.CreateMutexW.argtypes = (wt.LPVOID, wt.BOOL, wt.LPCWSTR)
kernel32.CreateMutexW.restype = wt.HANDLE
kernel32.GetTickCount.argtypes = ()
kernel32.GetTickCount.restype = wt.DWORD

shell32.ShellExecuteW.argtypes = (
    wt.HWND,
    wt.LPCWSTR,
    wt.LPCWSTR,
    wt.LPCWSTR,
    wt.LPCWSTR,
    ctypes.c_int,
)
shell32.ShellExecuteW.restype = wt.HINSTANCE

dwmapi.DwmSetWindowAttribute.argtypes = (wt.HWND, wt.DWORD, ctypes.c_void_p, wt.DWORD)
dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long


@dataclass
class FlashResult:
    previous_hwnd: int
    game_hwnd: int
    focus_ok: bool
    sent: bool
    restored: bool
    focus_ms: int
    total_ms: int
    error: str = ""


def enable_dpi_awareness():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def enable_dark_titlebar(hwnd):
    try:
        top = user32.GetAncestor(hwnd, GA_ROOT)
        value = ctypes.c_int(1)
        dwmapi.DwmSetWindowAttribute(
            top, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(value), ctypes.sizeof(value)
        )
    except Exception:
        pass


def get_foreground():
    return int(user32.GetForegroundWindow() or 0)


def window_title(hwnd):
    try:
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        return buffer.value.strip()
    except Exception:
        return ""


def hwnd_process_id(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def thread_id(hwnd):
    return user32.GetWindowThreadProcessId(hwnd, None)


def process_image_name(pid):
    if not pid:
        return ""
    process = kernel32.OpenProcess(0x1000, False, pid)
    if not process:
        return ""
    try:
        buffer = ctypes.create_unicode_buffer(1024)
        size = wt.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(process, 0, buffer, ctypes.byref(size)):
            return buffer.value
    finally:
        kernel32.CloseHandle(process)
    return ""


def once_human_score(title, pid):
    exe = os.path.basename(process_image_name(pid)).lower().replace(" ", "")
    if "oncehuman" in exe or "once_human" in exe:
        return 3
    if exe:
        return 0
    raw_title = title.lower().replace("_", " ").replace("-", " ")
    normalized = " ".join(raw_title.split())
    if normalized in ("once human", "oncehuman"):
        return 2
    return 0


def is_once_human_window(hwnd):
    if not hwnd or not user32.IsWindow(hwnd):
        return False
    return once_human_score(window_title(hwnd), hwnd_process_id(hwnd)) > 0


def find_once_human_window():
    best = None
    best_score = 0
    best_area = 0

    def callback(hwnd, _lparam):
        nonlocal best, best_score, best_area
        try:
            if not hwnd or not user32.IsWindowVisible(hwnd):
                return 1
            title = window_title(hwnd)
            if not title:
                return 1
            pid = hwnd_process_id(hwnd)
            if not pid or pid == os.getpid():
                return 1
            score = once_human_score(title, pid)
            if score <= 0:
                return 1
            rect = wt.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            area = max(0, rect.right - rect.left) * max(0, rect.bottom - rect.top)
            score = score * 2 + (0 if user32.IsIconic(hwnd) else 1)
            if score > best_score or (score == best_score and area > best_area):
                best = (int(hwnd), title)
                best_score = score
                best_area = area
        except Exception:
            pass
        return 1

    try:
        user32.EnumWindows(WNDENUMPROC(callback), 0)
    except Exception:
        return None
    return best


def process_is_elevated(pid):
    if not pid:
        return False
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    advapi32.OpenProcessToken.argtypes = (wt.HANDLE, wt.DWORD, ctypes.POINTER(wt.HANDLE))
    advapi32.OpenProcessToken.restype = wt.BOOL
    advapi32.GetTokenInformation.argtypes = (
        wt.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wt.DWORD,
        ctypes.POINTER(wt.DWORD),
    )
    advapi32.GetTokenInformation.restype = wt.BOOL
    process = kernel32.OpenProcess(0x1000, False, pid)
    if not process:
        return False
    token = wt.HANDLE()
    try:
        if not advapi32.OpenProcessToken(process, 0x0008, ctypes.byref(token)):
            return False
        try:
            value = wt.DWORD()
            returned = wt.DWORD()
            ok = advapi32.GetTokenInformation(
                token,
                20,
                ctypes.byref(value),
                ctypes.sizeof(value),
                ctypes.byref(returned),
            )
            return bool(ok and value.value)
        finally:
            kernel32.CloseHandle(token)
    finally:
        kernel32.CloseHandle(process)


def target_needs_admin(hwnd):
    if process_is_elevated(os.getpid()):
        return False
    return process_is_elevated(hwnd_process_id(hwnd))


def relaunch_as_admin(script_path):
    if not sys_executable():
        return False
    arguments = '"{}"'.format(os.path.abspath(script_path))
    try:
        result = shell32.ShellExecuteW(
            None,
            "runas",
            sys_executable(),
            arguments,
            os.path.dirname(os.path.abspath(script_path)),
            1,
        )
    except Exception:
        return False
    return int(result or 0) > 32


def sys_executable():
    import sys

    return sys.executable


def acquire_single_instance(name):
    handle = kernel32.CreateMutexW(None, False, name)
    if not handle:
        return None, False
    already = ctypes.get_last_error() == ERROR_ALREADY_EXISTS
    return handle, already


def release_handle(handle):
    if handle:
        kernel32.CloseHandle(handle)


def find_window_by_title(title):
    return int(user32.FindWindowW(None, title) or 0)


def show_window(hwnd):
    if not hwnd or not user32.IsWindow(hwnd):
        return False
    user32.ShowWindow(hwnd, SW_RESTORE)
    user32.BringWindowToTop(hwnd)
    if user32.SetForegroundWindow(hwnd):
        return True
    return force_foreground(hwnd)


def message_box(text, caption=APP_TITLE):
    try:
        user32.MessageBoxW(None, text, caption, 0x00000040)
    except Exception:
        pass


def last_input_age_ms():
    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(LASTINPUTINFO)
    if not user32.GetLastInputInfo(ctypes.byref(info)):
        return None
    now = int(kernel32.GetTickCount()) & 0xFFFFFFFF
    return (now - int(info.dwTime)) & 0xFFFFFFFF


def send_mouse(button):
    try:
        down, up, _msg_down, _msg_up, _state = MOUSE_FLAGS[button]
    except KeyError:
        return False
    for flags, pause in ((down, 0.045), (up, 0.0)):
        inp = INPUT()
        inp.type = INPUT_MOUSE
        inp.mi.dwFlags = flags
        if not user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT)):
            return False
        if pause:
            time.sleep(pause)
    return True


def send_key(vk):
    scan = user32.MapVirtualKeyW(vk, 0)
    base = KEYEVENTF_SCANCODE if scan else 0
    for flags, pause in ((base, 0.05), (base | KEYEVENTF_KEYUP, 0.0)):
        inp = INPUT()
        inp.type = INPUT_KEYBOARD
        inp.ki.wVk = vk
        inp.ki.wScan = scan
        inp.ki.dwFlags = flags
        if not user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT)):
            return False
        if pause:
            time.sleep(pause)
    return True


def perform_foreground(binding):
    if binding.kind == "mouse":
        return send_mouse(getattr(binding, "button", "left"))
    return send_key(int(binding.vk))


def post_key(hwnd, vk):
    scan = user32.MapVirtualKeyW(vk, 0) & 0xFF
    down = 0x00000001 | (scan << 16)
    up = 0xC0000001 | (scan << 16)
    if not user32.PostMessageW(hwnd, WM_KEYDOWN, vk, down):
        return False
    time.sleep(0.05)
    return bool(user32.PostMessageW(hwnd, WM_KEYUP, vk, up))


def post_mouse(hwnd, button):
    try:
        _down, _up, msg_down, msg_up, state = MOUSE_FLAGS[button]
    except KeyError:
        return False
    rect = wt.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        return False
    width = int(rect.right - rect.left)
    height = int(rect.bottom - rect.top)
    if width <= 0 or height <= 0:
        return False
    x = width // 2
    y = height // 2
    position = ((y & 0xFFFF) << 16) | (x & 0xFFFF)
    user32.PostMessageW(hwnd, WM_MOUSEMOVE, 0, position)
    time.sleep(0.02)
    if not user32.PostMessageW(hwnd, msg_down, state, position):
        return False
    time.sleep(0.05)
    return bool(user32.PostMessageW(hwnd, msg_up, 0, position))


def perform_background_post(hwnd, binding):
    if binding.kind != "key":
        return False
    return post_key(hwnd, int(binding.vk))


def foreground_send_allowed(target_hwnd):
    foreground = get_foreground()
    return bool(
        target_hwnd
        and foreground
        and int(foreground) == int(target_hwnd)
        and is_once_human_window(target_hwnd)
    )


def _wait_for_foreground(hwnd, timeout_ms, should_stop=None):
    deadline = time.monotonic() + timeout_ms / 1000.0
    while time.monotonic() < deadline:
        if get_foreground() == int(hwnd):
            return True
        if should_stop is not None and should_stop():
            return False
        time.sleep(0.02)
    return get_foreground() == int(hwnd)


def force_foreground(hwnd):
    if not hwnd or not user32.IsWindow(hwnd):
        return False
    if get_foreground() == int(hwnd):
        return True
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    else:
        user32.ShowWindow(hwnd, SW_SHOW)
    user32.BringWindowToTop(hwnd)
    if user32.SetForegroundWindow(hwnd) or get_foreground() == int(hwnd):
        return True

    current = kernel32.GetCurrentThreadId()
    foreground = user32.GetForegroundWindow()
    foreground_tid = thread_id(foreground) if foreground else 0
    target_tid = thread_id(hwnd)
    attached = []
    try:
        for tid in (foreground_tid, target_tid):
            if tid and tid != current:
                if user32.AttachThreadInput(current, tid, True):
                    attached.append(tid)
        user32.BringWindowToTop(hwnd)
        user32.SetActiveWindow(hwnd)
        user32.SetFocus(hwnd)
        if user32.SetForegroundWindow(hwnd):
            return True
        return get_foreground() == int(hwnd)
    finally:
        for tid in attached:
            user32.AttachThreadInput(current, tid, False)


def focus_flash_send(game_hwnd, binding, should_stop=None):
    started = time.monotonic()
    previous = get_foreground()
    result = FlashResult(
        previous_hwnd=previous,
        game_hwnd=int(game_hwnd or 0),
        focus_ok=False,
        sent=False,
        restored=False,
        focus_ms=0,
        total_ms=0,
    )
    if not game_hwnd or not user32.IsWindow(game_hwnd):
        result.error = "Once Human window is closed"
        return result
    if should_stop is not None and should_stop():
        result.error = "stop requested"
        return result

    was_minimized = bool(user32.IsIconic(game_hwnd))
    try:
        if not force_foreground(game_hwnd):
            result.error = "could not focus Once Human"
            return result
        result.focus_ok = _wait_for_foreground(game_hwnd, 700, should_stop)
        result.focus_ms = int((time.monotonic() - started) * 1000)
        if not result.focus_ok:
            result.error = "Once Human did not become foreground"
            return result
        if should_stop is not None and should_stop():
            result.error = "stop requested"
            return result
        if get_foreground() != int(game_hwnd):
            result.error = "foreground changed before send"
            return result
        result.sent = perform_foreground(binding)
        time.sleep(0.04)
    finally:
        if was_minimized:
            user32.ShowWindow(game_hwnd, SW_MINIMIZE)
        if previous and previous != int(game_hwnd):
            for _attempt in range(2):
                force_foreground(previous)
                if get_foreground() == int(previous):
                    break
                time.sleep(0.03)
            result.restored = _wait_for_foreground(previous, 700, None)
        else:
            result.restored = True
        result.total_ms = int((time.monotonic() - started) * 1000)
        if result.focus_ok and not result.restored:
            result.error = (
                result.error + "; " if result.error else ""
            ) + "could not restore previous window"
    return result

