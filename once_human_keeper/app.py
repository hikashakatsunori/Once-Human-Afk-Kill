"""Entry point for Once Human AFK Keeper."""

import os
import sys
import time
import traceback

from . import win32
from .hotkeys import HotkeyManager
from .ui import App

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAUNCHER_PATH = os.path.join(PROJECT_ROOT, "afk_clicker.py")
MUTEX_NAME = "Local\\OnceHumanAfkKeeperV2"


def _write_error(text):
    path = os.path.join(PROJECT_ROOT, "error.log")
    try:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(time.strftime("%Y-%m-%d %H:%M:%S") + "\n" + text + "\n\n")
    except OSError:
        pass


def main():
    selftest = "--selftest" in sys.argv
    if selftest:
        try:
            win32.enable_dpi_awareness()
            app = App(selftest=True)
            app.root.after(1500, app.close)
            app.root.mainloop()
            print("selftest ok")
        except Exception:
            _write_error(traceback.format_exc())
            raise
        return

    handle = None
    app = None
    manager = None
    try:
        existing = win32.find_window_by_title(win32.APP_TITLE)
        if existing:
            win32.show_window(existing)
            return
        if not win32.process_is_elevated(os.getpid()):
            if win32.relaunch_as_admin(LAUNCHER_PATH):
                return
        win32.enable_dpi_awareness()
        handle, already_running = win32.acquire_single_instance(MUTEX_NAME)
        if already_running:
            existing = win32.find_window_by_title(win32.APP_TITLE)
            if existing:
                win32.show_window(existing)
            return
        app = App(selftest=False)
        manager = HotkeyManager(app.events, app.panic_event)
        app.hotkey_manager = manager
        manager.start()
        app.root.mainloop()
    except Exception:
        _write_error(traceback.format_exc())
        try:
            win32.message_box(
                "Once Human AFK Keeper failed to start. Details were written to error.log."
            )
        except Exception:
            pass
    finally:
        if manager is not None:
            manager.stop()
        if app is not None:
            app.close()
        if handle is not None:
            win32.release_handle(handle)

