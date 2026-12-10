import os
import queue
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from once_human_keeper import bindings, engine, win32

GAME = 500
OTHER = 600


class FakeWin:
    foreground = OTHER

    def __init__(self):
        self.calls = []
        self.flash_result = None

    def is_once_human_window(self, hwnd):
        return int(hwnd) == GAME

    def get_foreground(self):
        return FakeWin.foreground

    def foreground_send_allowed(self, target):
        return int(FakeWin.foreground) == int(target) and int(target) == GAME

    def perform_foreground(self, binding):
        self.calls.append(("foreground", binding.slot, binding.vk))
        return True

    def perform_background_post(self, hwnd, binding):
        self.calls.append(("silent", binding.slot, binding.vk))
        return True

    def focus_flash_send(self, hwnd, binding, should_stop=None):
        self.calls.append(("flash", binding.slot, binding.vk))
        return win32.FlashResult(
            previous_hwnd=OTHER,
            game_hwnd=GAME,
            focus_ok=True,
            sent=True,
            restored=True,
            focus_ms=40,
            total_ms=120,
        )

    def last_input_age_ms(self):
        return 10000


def make_bindings(mouse=False, key=True, custom_vk=0x58):
    return [
        bindings.Binding("slot1", "mouse", enabled=mouse, button="left"),
        bindings.Binding("slot2", "mouse", enabled=False, button="right"),
        bindings.Binding("slot3", "key", enabled=key, vk=custom_vk, name="X"),
        bindings.Binding("slot4", "key", enabled=False, vk=0x43, name="C"),
    ]


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.fake = FakeWin()
        self._real = engine.win32
        engine.win32 = self.fake
        FakeWin.foreground = OTHER

    def tearDown(self):
        engine.win32 = self._real

    def run_worker(self, config, seconds, panic=None):
        events = queue.Queue()
        worker = engine.AutoWorker(
            lambda: config, events, panic or threading.Event(), idle_gate_ms=0
        )
        worker.start()
        end = time.monotonic() + seconds
        while time.monotonic() < end and worker.is_alive():
            time.sleep(0.03)
        state = worker.snapshot()
        worker.stop()
        worker.join(1.0)
        return worker, state

    def config(self, **overrides):
        data = {
            "bindings": make_bindings(),
            "mode": "gap",
            "gap": 0.2,
            "jitter": False,
            "background_enabled": True,
            "background_method": "silent",
            "target_hwnd": GAME,
        }
        data.update(overrides)
        return data

    def test_delivery_mode(self):
        self.assertEqual(engine.delivery_mode(GAME, GAME, True, False), "foreground")
        self.assertEqual(engine.delivery_mode(GAME, OTHER, True, True), "background")
        self.assertEqual(engine.delivery_mode(GAME, OTHER, True, False), "hold")
        self.assertEqual(engine.delivery_mode(GAME, OTHER, False, True), "closed")

    def test_silent_mode_is_keyboard_only(self):
        worker, state = self.run_worker(
            self.config(bindings=make_bindings(mouse=True, key=True)), 0.75
        )
        self.assertTrue(self.fake.calls)
        self.assertTrue(all(call[0] == "silent" for call in self.fake.calls))
        self.assertTrue(all(call[1] == "slot3" for call in self.fake.calls))
        self.assertFalse(worker.is_alive())

    def test_focus_flash_can_send_mouse_in_background(self):
        self.run_worker(
            self.config(
                bindings=make_bindings(mouse=True, key=False),
                background_method="focus_flash",
            ),
            0.7,
        )
        self.assertTrue(self.fake.calls)
        self.assertTrue(
            all(call[0] == "flash" and call[1] == "slot1" for call in self.fake.calls)
        )

    def test_foreground_sends_custom_vk(self):
        FakeWin.foreground = GAME
        self.run_worker(
            self.config(
                bindings=make_bindings(mouse=False, key=True, custom_vk=0x45),
                background_enabled=False,
            ),
            0.55,
        )
        self.assertTrue(self.fake.calls)
        self.assertEqual(self.fake.calls[0], ("foreground", "slot3", 0x45))

    def test_non_game_target_pauses(self):
        fake = self.fake
        fake.is_once_human_window = lambda hwnd: False
        worker, state = self.run_worker(self.config(), 0.5)
        self.assertEqual(state.get("phase"), "holding")
        self.assertEqual(self.fake.calls, [])

    def test_background_disabled_pauses(self):
        worker, state = self.run_worker(
            self.config(background_enabled=False), 0.5
        )
        self.assertEqual(state.get("phase"), "holding")
        self.assertEqual(state.get("reason"), "Once Human is not focused")
        self.assertEqual(self.fake.calls, [])

    def test_panic_stops_worker(self):
        panic = threading.Event()
        events = queue.Queue()
        worker = engine.AutoWorker(
            lambda: self.config(gap=30.0), events, panic, idle_gate_ms=0
        )
        worker.start()
        time.sleep(0.15)
        panic.set()
        worker.join(1.0)
        self.assertFalse(worker.is_alive())
        self.assertEqual(self.fake.calls, [])


if __name__ == "__main__":
    unittest.main()

