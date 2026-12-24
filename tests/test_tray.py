# SPDX-License-Identifier: GPL-2.0-only
"""Tests that need neither hardware nor a screen. Run: python -m unittest discover tests"""
import json
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import esp_on_fire  # noqa: E402
import tray  # noqa: E402


def pad(*buttons, lt=0, rt=0):
    return {"buttons": set(buttons), "left": (0, 0), "right": (0, 0), "lt": lt, "rt": rt}


class LiveTest(unittest.TestCase):
    def test_short_tap_stays_visible(self):
        live = tray.Live()
        live.send(pad("A"))
        live.send(pad())
        self.assertIn("A", live.read()[1])
        with mock.patch.object(time, "monotonic", return_value=time.monotonic() + 1):
            self.assertNotIn("A", live.read()[1])

    def test_held_button_is_listed_once(self):
        live = tray.Live()
        for _ in range(5):
            live.send(pad("B", lt=200))
        self.assertEqual(sorted(live.read()[2]), ["B", "LT"])


class PadOutputTest(unittest.TestCase):
    def setUp(self):
        self.pads, self.problems = [], []
        outer = self

        class Pad:
            broken = False

            def __init__(self):
                outer.pads.append(self)

            def send(self, p):
                if self.broken:
                    raise RuntimeError("driver gone")
        self.output = tray.PadOutput(types.SimpleNamespace(XboxPad=Pad), tray.Live(), True, self.problems.append)

    def test_pad_exists_only_with_controller(self):
        self.output.send(pad("A"))
        self.assertEqual(self.pads, [])
        self.output.connected(True)
        self.output.connected(False)
        self.output.tick()
        self.assertIsNotNone(self.output.pad)           # a short dropout does not unplug it
        self.output.connected(True)
        self.assertEqual(len(self.pads), 1)
        self.output.connected(False)
        with mock.patch.object(time, "monotonic", return_value=time.monotonic() + 61):
            self.output.tick()
        self.assertIsNone(self.output.pad)

    def test_driver_problem_does_not_stop_the_connection(self):
        self.output.connected(True)
        self.pads[0].broken = True
        self.output.send(pad("A"))
        self.output.send(pad("B"))
        self.assertEqual(len(self.problems), 1)


class SkinTest(unittest.TestCase):
    def test_supplied_skins(self):
        self.assertEqual(set(tray.skin_names().values()), {"Neutral", "Cyberpunk Neon", "Steampunk Gold", "Mystery Dark"})
        for folder in tray.skin_names():
            skin = tray.read_skin(tray.SKIN_FOLDER / folder)
            self.assertEqual(set(skin["buttons"]), set(tray.BUTTONS))
            for name in ("base", "stick", "stick-pressed", *tray.BUTTONS):
                for suffix in ("", "@2x"):
                    self.assertTrue((tray.SKIN_FOLDER / folder / f"{name}{suffix}.png").is_file(), (folder, name))

    def test_bad_skins_are_rejected(self):
        good = json.loads((tray.SKIN_FOLDER / tray.DEFAULT_SKIN / "skin.json").read_text(encoding="utf-8"))
        changes = [("size", [99999, 5]), ("size", "big"), ("background", "red; x"), ("buttons", {"A": [1]}), ("buttons", {"A": [True, 5]}),
                   ("sticks", {"left": {"center": [1, 2]}}), ("triggers", {}), ("triggers", []), ("buttons", None),
                   ("sticks", {"left": {"center": [1, 2], "travel": float("nan")}})]
        with tempfile.TemporaryDirectory() as folder:
            texts = [json.dumps({**good, k: v}) for k, v in changes] + ["", "[]", "{", "[" * 90000, '"x"', "null"]
            for text in texts:
                (Path(folder) / "skin.json").write_text(text, encoding="utf-8")
                with self.subTest(text[:80]), self.assertRaises(tray.SkinError):
                    tray.read_skin(Path(folder))

    def test_button_names_match_the_program(self):
        known = set(esp_on_fire.BUTTONS.values()) | {n for v in esp_on_fire.DPAD.values() for n in v}
        self.assertEqual(known, (set(tray.BUTTONS) - {"LT", "RT"}) | {"L3", "R3"})


if __name__ == "__main__":
    unittest.main()
