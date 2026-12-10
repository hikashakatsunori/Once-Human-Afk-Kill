import ctypes
import ctypes.wintypes as wt
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from once_human_keeper import win32

user32 = win32.user32
kernel32 = win32.kernel32
WNDPROC = ctypes.WINFUNCTYPE(wt.LPARAM, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wt.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wt.HINSTANCE),
        ("hIcon", wt.HICON),
        ("hCursor", wt.HANDLE),
        ("hbrBackground", wt.HBRUSH),
        ("lpszMenuName", wt.LPCWSTR),
        ("lpszClassName", wt.LPCWSTR),
    ]


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wt.HWND),
        ("message", wt.UINT),
        ("wParam", wt.WPARAM),
        ("lParam", wt.LPARAM),
        ("time", wt.DWORD),
        ("pt", wt.POINT),
    ]


user32.RegisterClassW.argtypes = (ctypes.POINTER(WNDCLASSW),)
user32.RegisterClassW.restype = wt.ATOM
user32.CreateWindowExW.argtypes = (
    wt.DWORD,
    wt.LPCWSTR,
    wt.LPCWSTR,
    wt.DWORD,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wt.HWND,
    wt.HMENU,
    wt.HINSTANCE,
    wt.LPVOID,
)
user32.CreateWindowExW.restype = wt.HWND
user32.DefWindowProcW.argtypes = (wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
user32.DefWindowProcW.restype = wt.LPARAM
user32.PeekMessageW.argtypes = (
    ctypes.POINTER(MSG),
    wt.HWND,
    wt.UINT,
    wt.UINT,
    wt.UINT,
)
user32.PeekMessageW.restype = wt.BOOL
user32.TranslateMessage.argtypes = (ctypes.POINTER(MSG),)
user32.DispatchMessageW.argtypes = (ctypes.POINTER(MSG),)
user32.DispatchMessageW.restype = wt.LPARAM
user32.DestroyWindow.argtypes = (wt.HWND,)
user32.SetWindowTextW.argtypes = (wt.HWND, wt.LPCWSTR)
user32.SetWindowTextW.restype = wt.BOOL
kernel32.GetModuleHandleW.argtypes = (wt.LPCWSTR,)
kernel32.GetModuleHandleW.restype = wt.HMODULE


class Win32MessageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.received = []
        cls.callback = WNDPROC(cls._wndproc)
        instance = kernel32.GetModuleHandleW(None)
        cls.class_name = "KeeperTestWindow"
        wc = WNDCLASSW()
        wc.lpfnWndProc = cls.callback
        wc.hInstance = instance
        wc.lpszClassName = cls.class_name
        user32.RegisterClassW(ctypes.byref(wc))
        cls.hwnd = user32.CreateWindowExW(
            0,
            cls.class_name,
            "ONCE_HUMAN",
            0x00CF0000,
            40,
            40,
            400,
            300,
            None,
            None,
            instance,
            None,
        )
        if not cls.hwnd:
            raise RuntimeError("could not create test window")

    @classmethod
    def _wndproc(cls, hwnd, message, wparam, lparam):
        if message == win32.WM_KEYDOWN:
            cls.received.append(("keydown", int(wparam)))
        elif message == win32.WM_KEYUP:
            cls.received.append(("keyup", int(wparam)))
        elif message == win32.WM_LBUTTONDOWN:
            cls.received.append(("leftdown", int(lparam)))
        elif message == win32.WM_LBUTTONUP:
            cls.received.append(("leftup", int(lparam)))
        return user32.DefWindowProcW(hwnd, message, wparam, lparam)

    @classmethod
    def tearDownClass(cls):
        if cls.hwnd:
            user32.DestroyWindow(cls.hwnd)

    def pump(self, seconds=0.5):
        end = time.monotonic() + seconds
        message = MSG()
        while time.monotonic() < end:
            while user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 1):
                user32.TranslateMessage(ctypes.byref(message))
                user32.DispatchMessageW(ctypes.byref(message))
            time.sleep(0.003)

    def test_identity_title_match_and_rejection(self):
        win32.user32.SetWindowTextW(self.hwnd, "ONCE_HUMAN")
        self.assertFalse(win32.is_once_human_window(self.hwnd))
        original = win32.process_image_name
        win32.process_image_name = lambda pid: ""
        try:
            self.assertTrue(win32.is_once_human_window(self.hwnd))
        finally:
            win32.process_image_name = original
        win32.user32.SetWindowTextW(
            self.hwnd, "Echo War in 20 SECONDS - Once Human - YouTube"
        )
        self.assertFalse(win32.is_once_human_window(self.hwnd))
        win32.user32.SetWindowTextW(self.hwnd, "ONCE_HUMAN")

    def test_post_key_and_mouse(self):
        self.received.clear()
        self.assertTrue(win32.post_key(self.hwnd, 0x45))
        self.assertTrue(win32.post_mouse(self.hwnd, "left"))
        self.pump(0.6)
        names = [item[0] for item in self.received]
        self.assertIn("keydown", names)
        self.assertIn("keyup", names)
        self.assertIn("leftdown", names)
        self.assertIn("leftup", names)
        self.assertEqual(
            [value for name, value in self.received if name == "keydown"], [0x45]
        )

    def test_single_instance_mutex(self):
        name = "Local\\KeeperTestMutex_" + str(os.getpid()) + "_" + str(int(time.time()))
        handle, already = win32.acquire_single_instance(name)
        self.assertFalse(already)
        second, already_second = win32.acquire_single_instance(name)
        self.assertTrue(already_second)
        win32.release_handle(second)
        win32.release_handle(handle)


if __name__ == "__main__":
    unittest.main()
