# SPDX-License-Identifier: GPL-2.0-only
"""Opens the real icon, menu and window on Windows and takes pictures. Used by the "Windows" check.

Usage: python tests/windows_ui.py OUTPUT_FOLDER   (needs pillow)
"""
import sys
import tkinter as tk
import traceback
from pathlib import Path

from PIL import Image, ImageChops, ImageGrab, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import esp_on_fire  # noqa: E402
import tray  # noqa: E402

OUT = Path(sys.argv.pop(1))
OUT.mkdir(parents=True, exist_ok=True)
errors = []


def main():
    sys.argv = ["esp_on_fire.py", "--demo"]
    assert tray.only_instance(), "another instance is running"
    app = tray.App(esp_on_fire, esp_on_fire.parse_arguments(), tk)
    app.root.report_callback_exception = lambda *e: errors.append("".join(traceback.format_exception(*e)))
    steps = []

    def picture(name):
        screen = ImageGrab.grab().convert("RGB")
        screen.save(OUT / f"{name}.png")
        return screen

    def skin_visible(folder):
        """The canvas on the screen has to look like the skin; moving parts make a small difference."""
        c, base = app.canvas, Image.open(tray.SKIN_FOLDER / folder / "base.png").convert("RGBA")
        x, y = c.winfo_rootx(), c.winfo_rooty()
        shown = picture(folder).crop((x, y, x + base.width, y + base.height))
        expected = Image.new("RGBA", base.size, c.cget("background"))
        expected.alpha_composite(base)
        difference = sum(ImageStat.Stat(ImageChops.difference(shown, expected.convert("RGB"))).mean) / 3
        check(difference < 12, f"{folder} is on the screen (difference {difference:.1f} of 255)")

    def menu_visible():
        picture("menu")
        check(bool(tray.user32.FindWindowW("#32768", None)), "the menu is open")

    for folder in tray.skin_names():
        steps += [(1500, lambda f=folder: app.choose_skin(f)), (1200, lambda f=folder: skin_visible(f))]
    steps += [
        (300, lambda: app.tray.notify("Notification test")),
        (300, lambda: tray.user32.PostMessageW(app.tray.window, tray.CALLBACK, 0, 0x0205)),     # right click
        (1500, menu_visible),
        (300, lambda: tray.user32.PostMessageW(app.tray.window, 0x001F, 0, 0)),                 # close the menu
        (500, app.hide),
        (500, lambda: check(app.root.state() == "withdrawn", "window is hidden")),
        (300, lambda: tray.user32.PostMessageW(app.tray.window, tray.CALLBACK, 0, 0x0202)),     # left click
        (800, lambda: check(app.root.state() == "normal", "window is back after a click on the icon")),
        (100, app.toggle_autostart), (100, lambda: check(tray.autostart_enabled(app.o), "autostart on: " + tray.autostart_command(app.o))),
        (100, app.toggle_autostart), (100, lambda: check(not tray.autostart_enabled(app.o), "autostart off")),
        (300, app.quit)]

    def check(ok, text):
        print("ok  " if ok else "FAIL", text)
        if not ok:
            errors.append(text)

    def step():
        delay, action = steps.pop(0)

        def go():
            try:
                action()
            except Exception:
                errors.append(traceback.format_exc())
            if steps and app.root:
                step()
        app.root.after(delay, go)

    step()
    app.run()
    check(app.tray is not None and app.tray.works, "icon was created")
    check(not app.tray.is_alive(), "icon thread has ended")
    print(*errors, sep="\n")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
