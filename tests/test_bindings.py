import json
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from once_human_keeper import bindings


class BindingTests(unittest.TestCase):
    def test_defaults(self):
        settings = bindings.default_settings()
        self.assertEqual(settings.bindings["slot3"].label(), "Key X")
        self.assertTrue(settings.bindings["slot3"].enabled)
        self.assertFalse(settings.bindings["slot1"].enabled)
        self.assertEqual(settings.background_method, "silent")

    def test_migrate_old_schema(self):
        old = {
            "actions": {"left": True, "right": True, "x": True, "c": True},
            "mode": "gap",
            "gap": 20,
            "jitter": True,
            "background": {"enabled": True, "method": "post"},
        }
        settings = bindings.settings_from_dict(old)
        self.assertTrue(all(settings.bindings[slot].enabled for slot in bindings.SLOT_ORDER))
        self.assertEqual(settings.mode, "gap")
        self.assertEqual(settings.gap, 20.0)
        self.assertTrue(settings.background_enabled)
        self.assertEqual(settings.background_method, "silent")

    def test_middle_mouse_binding(self):
        item = bindings.Binding("slot1", "mouse", enabled=True, button="middle")
        self.assertEqual(item.label(), "Middle Click")
        data = bindings.settings_from_dict(
            {"bindings": {"slot1": {"kind": "mouse", "button": "middle", "enabled": True}}}
        )
        self.assertEqual(data.bindings["slot1"].button, "middle")

    def test_migrate_old_background_bool(self):
        settings = bindings.settings_from_dict(
            {"actions": {"x": True}, "background": True}
        )
        self.assertTrue(settings.background_enabled)
        self.assertEqual(settings.background_method, "silent")

    def test_new_round_trip_and_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "settings.json")
            with open(path, "w", encoding="utf-8") as handle:
                json.dump({"actions": {"x": True}, "gap": 20}, handle)
            settings = bindings.default_settings()
            settings.bindings["slot3"].vk = 0x45
            settings.bindings["slot3"].name = "E"
            settings.background_method = "focus_flash"
            bindings.save_settings(path, settings)
            loaded = bindings.load_settings(path)
            self.assertEqual(loaded.bindings["slot3"].vk, 0x45)
            self.assertEqual(loaded.bindings["slot3"].label(), "Key E")
            self.assertEqual(loaded.background_method, "focus_flash")
            self.assertTrue(os.path.exists(os.path.join(folder, "settings.v1.backup.json")))
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            self.assertEqual(data["version"], 2)
            self.assertIn("bindings", data)

    def test_key_mapping(self):
        letter = SimpleNamespace(keysym="e", keycode=69)
        self.assertEqual(bindings.key_from_tk_event(letter), (0x45, "E"))
        f5 = SimpleNamespace(keysym="F5", keycode=116)
        self.assertEqual(bindings.key_from_tk_event(f5), (0x74, "F5"))
        space = SimpleNamespace(keysym="space", keycode=32)
        self.assertEqual(bindings.key_from_tk_event(space), (0x20, "Space"))
        modifier = SimpleNamespace(keysym="Shift_L", keycode=16)
        self.assertIsNone(bindings.key_from_tk_event(modifier))

    def test_invalid_new_values_fall_back(self):
        data = {
            "bindings": {
                "slot3": {"kind": "key", "vk": 16, "name": "Shift", "enabled": True},
            },
            "mode": "bad",
            "gap": 999,
            "background": {"enabled": True, "method": "bad"},
        }
        settings = bindings.settings_from_dict(data)
        self.assertEqual(settings.bindings["slot3"].vk, 0x58)
        self.assertEqual(settings.mode, bindings.DEFAULT_MODE)
        self.assertEqual(settings.gap, bindings.DEFAULT_GAP)
        self.assertEqual(settings.background_method, "silent")


if __name__ == "__main__":
    unittest.main()

