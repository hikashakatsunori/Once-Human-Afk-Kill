"""Delivery engine for Once Human AFK Keeper.

The engine knows nothing about Tk. It selects enabled bindings, schedules them,
and delivers through the win32 layer. A shared panic event stops it even when the
UI is unresponsive.
"""

import queue
import random
import threading
import time

from . import win32

CYCLE_SECONDS = 60.0


def delivery_mode(target_hwnd, foreground_hwnd, target_valid, background_enabled):
    if not target_valid:
        return "closed"
    if target_hwnd and foreground_hwnd and int(target_hwnd) == int(foreground_hwnd):
        return "foreground"
    if background_enabled:
        return "background"
    return "hold"


class AutoWorker(threading.Thread):
    def __init__(
        self,
        config_getter,
        events,
        panic_event=None,
        idle_gate_ms=600,
        idle_max_wait_ms=5000,
    ):
        super().__init__(daemon=True, name="auto-input")
        self.config_getter = config_getter
        self.events = events
        self.stop_event = threading.Event()
        self.panic_event = panic_event or threading.Event()
        self.idle_gate_ms = idle_gate_ms
        self.idle_max_wait_ms = idle_max_wait_ms
        self.state_lock = threading.Lock()
        self.state = {
            "phase": "idle",
            "reason": "",
            "next_action": None,
            "next_action_id": None,
            "due": 0.0,
            "gap": 0.0,
            "last_action": None,
            "delivery": "",
            "flash_ms": 0,
        }

    def stop(self):
        self.stop_event.set()

    def snapshot(self):
        with self.state_lock:
            return dict(self.state)

    def _publish(self, **values):
        with self.state_lock:
            self.state.update(values)

    def _should_stop(self):
        return self.stop_event.is_set() or self.panic_event.is_set()

    def _sleep(self, seconds):
        end = time.monotonic() + seconds
        while not self._should_stop():
            remaining = end - time.monotonic()
            if remaining <= 0:
                return True
            if self.stop_event.wait(min(remaining, 0.1)):
                return False
        return False

    def _pause(self, seconds):
        if self.stop_event.wait(seconds):
            return False
        return not self._should_stop()

    def _wait_for_idle(self):
        if self.idle_gate_ms <= 0:
            return True
        started = time.monotonic()
        while not self._should_stop():
            age = win32.last_input_age_ms()
            if age is None or age >= self.idle_gate_ms:
                return True
            if (time.monotonic() - started) * 1000.0 >= self.idle_max_wait_ms:
                return True
            self._publish(
                phase="waiting_idle",
                reason="waiting for a pause in your typing",
                due=0.0,
                gap=0.0,
            )
            if not self._pause(0.1):
                return False
        return False

    def _target_state(self, target):
        valid = bool(target) and win32.is_once_human_window(target)
        foreground = win32.get_foreground()
        focused = bool(valid and foreground and int(foreground) == int(target))
        return valid, foreground, focused

    def _selectable(self, enabled, background_enabled, method, focused):
        if focused:
            return list(enabled)
        if background_enabled and method == "silent":
            return [item for item in enabled if item.kind == "key"]
        return list(enabled)

    def run(self):
        last_id = None
        while not self._should_stop():
            config = self.config_getter()
            enabled = [item for item in config.get("bindings", []) if item.enabled]
            if not enabled:
                self._publish(phase="waiting", next_action=None, due=0.0, gap=0.0)
                if self._pause(0.5) is False:
                    break
                continue

            target = config.get("target_hwnd") or 0
            background_enabled = bool(config.get("background_enabled", True))
            method = config.get("background_method", "silent")
            if method == "post":
                method = "silent"
            if method not in ("silent", "focus_flash"):
                method = "silent"
            target_valid, _foreground, focused = self._target_state(target)
            selectable = self._selectable(enabled, background_enabled, method, focused)
            if not selectable:
                self._publish(
                    phase="waiting",
                    next_action=None,
                    reason="silent background mode needs an enabled key binding",
                    due=0.0,
                    gap=0.0,
                )
                if self._pause(0.5) is False:
                    break
                continue

            if last_id in [item.slot for item in selectable]:
                slots = [item.slot for item in selectable]
                action = selectable[(slots.index(last_id) + 1) % len(selectable)]
            else:
                action = selectable[0]

            if config.get("mode") == "cycle":
                gap = CYCLE_SECONDS / len(selectable)
            else:
                gap = float(config.get("gap", 20.0))
            gap = max(0.1, min(gap, CYCLE_SECONDS))
            wait = gap
            if config.get("jitter", True):
                wait = gap * random.uniform(0.9, 1.1)
            wait = min(wait, CYCLE_SECONDS - 0.5)
            wait = max(0.1, wait)

            label = action.label()
            due = time.monotonic() + wait
            self._publish(
                phase="waiting",
                reason="",
                next_action=label,
                next_action_id=action.slot,
                due=due,
                gap=wait,
                delivery="foreground" if focused else ("silent" if method == "silent" else "focus_flash"),
            )
            if not self._sleep(wait):
                break

            target = config.get("target_hwnd") or 0
            background_enabled = bool(config.get("background_enabled", True))
            method = config.get("background_method", "silent")
            if method == "post":
                method = "silent"
            if method not in ("silent", "focus_flash"):
                method = "silent"
            target_valid, foreground, focused = self._target_state(target)
            mode = delivery_mode(target, foreground, target_valid, background_enabled)

            holding = False
            while mode in ("hold", "closed") and not self._should_stop():
                reason = "Once Human was closed" if mode == "closed" else "Once Human is not focused"
                if not holding:
                    self.events.put(("log", "Paused - " + reason + "."))
                    holding = True
                self._publish(
                    phase="holding", reason=reason, due=0.0, gap=0.0, delivery=mode
                )
                if not self._pause(0.4):
                    break
                target_valid, foreground, focused = self._target_state(target)
                mode = delivery_mode(target, foreground, target_valid, background_enabled)

            if self._should_stop():
                break
            if holding:
                self.events.put(("log", "Input resumed."))

            self._publish(phase="sending", last_action=action.label(), delivery=mode)
            delivery = mode
            ok = False
            error = ""
            flash_ms = 0
            if mode == "foreground":
                if win32.foreground_send_allowed(target):
                    ok = win32.perform_foreground(action)
                    delivery = "foreground"
                    if not ok:
                        error = "SendInput failed"
                elif background_enabled and target_valid:
                    mode = "background"
                    delivery = "background"
                else:
                    error = "Once Human is not focused"

            if mode == "background" and not ok:
                if method == "silent":
                    if action.kind != "key":
                        delivery = "skipped"
                        self.events.put(
                            (
                                "log",
                                "Skipped "
                                + label
                                + " - silent mode sends keys only; mouse clicks are foreground-only.",
                            )
                        )
                    elif not target_valid:
                        delivery = "none"
                        error = "Once Human window is not valid"
                    else:
                        ok = win32.perform_background_post(target, action)
                        delivery = "silent"
                        if not ok:
                            error = "Silent PostMessage failed"
                elif method == "focus_flash":
                    if not target_valid:
                        delivery = "none"
                        error = "Once Human window is not valid"
                    elif not self._wait_for_idle():
                        break
                    else:
                        flash = win32.focus_flash_send(
                            target, action, should_stop=self._should_stop
                        )
                        flash_ms = flash.total_ms
                        ok = flash.sent
                        delivery = "focus_flash"
                        if ok:
                            restore_text = "focus restored" if flash.restored else "focus NOT restored"
                            self.events.put(
                                (
                                    "log",
                                    "Sent {} via focus flash ({} ms focus, {} ms total, {}).".format(
                                        label, flash.focus_ms, flash.total_ms, restore_text
                                    ),
                                )
                            )
                        else:
                            error = flash.error or "focus flash failed"
            elif mode not in ("foreground", "background"):
                error = "Once Human is not available"

            last_id = action.slot
            if delivery == "skipped":
                pass
            elif ok:
                if delivery == "foreground":
                    self.events.put(("log", "Sent " + label + " (foreground)."))
                elif delivery == "silent":
                    self.events.put(("log", "Posted " + label + " silently to background Once Human."))
            elif delivery != "none":
                self.events.put(("log", "Failed to deliver " + label + ": " + (error or "unknown error") + "."))

        self._publish(phase="stopped", next_action=None, next_action_id=None, due=0.0, gap=0.0)

