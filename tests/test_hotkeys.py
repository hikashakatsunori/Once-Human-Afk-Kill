import os
import queue
import sys
import threading
import time
import unittest
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from once_human_keeper import hotkeys, win32


class HotkeyActionTests(unittest.TestCase):
    def test_stop_sets_panic_and_event(self):
        events = queue.Queue()
        panic = threading.Event()
        manager = hotkeys.HotkeyManager(events, panic)
        manager.handle_action("stop")
        self.assertTrue(panic.is_set())
        self.assertEqual(events.get_nowait(), ("hotkey", "stop"))

    def test_toggle_and_show_queue_events(self):
        events = queue.Queue()
        manager = hotkeys.HotkeyManager(events, threading.Event())
        manager.handle_action("toggle")
        manager.handle_action("show")
        self.assertEqual(events.get_nowait(), ("hotkey", "toggle"))
        self.assertEqual(events.get_nowait(), ("hotkey", "show"))

    def test_exit_sets_panic_and_calls_hard_exit(self):
        events = queue.Queue()
        panic = threading.Event()
        called = []
        manager = hotkeys.HotkeyManager(events, panic)
        with mock.patch.object(hotkeys.os, "_exit", lambda code: called.append(code)):
            manager.handle_action("exit")
        self.assertTrue(panic.is_set())
        self.assertEqual(called, [0])


class ElevationTests(unittest.TestCase):
    def test_relaunch_uses_runas(self):
        calls = []

        def fake_shell(*args):
            calls.append(args)
            return 42

        original = win32.shell32
        win32.shell32 = SimpleNamespace(ShellExecuteW=fake_shell)
        try:
            result = win32.relaunch_as_admin(os.path.join(os.getcwd(), "afk_clicker.py"))
        finally:
            win32.shell32 = original
        self.assertTrue(result)
        self.assertEqual(calls[0][1], "runas")
        self.assertIn("afk_clicker.py", calls[0][3])


if __name__ == "__main__":
    unittest.main()
