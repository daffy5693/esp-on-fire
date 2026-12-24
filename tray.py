# SPDX-License-Identifier: GPL-2.0-only
"""Icon next to the clock and controller window for ESP on Fire.

Started by esp_on_fire.py with --tray or --demo. Three threads work together:
the window (Tk, main thread), the icon (Windows message loop) and the connection
to the board (run() in esp_on_fire.py). They only meet in Live, Control and App.post().
"""
import ctypes
import json
import math
import os
import queue
import re
import subprocess
import sys
import threading
import time
import traceback
from collections import deque
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
SKIN_FOLDER = FOLDER / "skins"
SETTINGS_FILE = FOLDER / "settings.json"
DEFAULT_SKIN = "cyberpunk-neon"
TITLE = "ESP on Fire"
WINDOWS = os.name == "nt"
BUTTONS = ("A", "B", "X", "Y", "LB", "RB", "LT", "RT", "UP", "DOWN", "LEFT", "RIGHT", "BACK", "START", "GUIDE")
SHOWN_AS = {"UP": "\u2191", "DOWN": "\u2193", "LEFT": "\u2190", "RIGHT": "\u2192", "GUIDE": "Home", "BACK": "Back",
            "START": "Menu"}
NEUTRAL = {"buttons": set(), "left": (0, 0), "right": (0, 0), "lt": 0, "rt": 0}
# Messages of the main loop that deserve a notification
PROBLEMS = ("Cannot use", "Cannot search", "Found several", "The firmware on the board", "Setup finished, but",
            "[ESP] ERROR", "No reply to our packets")


# ---------- What the controller does right now ----------
class Live:
    """Written by the connection thread, read by the window."""
    SHOW_AT_LEAST = 0.15                        # seconds, so that short taps are visible

    def __init__(self):
        self.lock, self.pad, self.until, self.recent = threading.Lock(), NEUTRAL, {}, deque(maxlen=8)

    def send(self, p):
        now = time.monotonic()
        held = p["buttons"] | {n for n, v in (("LT", p["lt"]), ("RT", p["rt"])) if v > 30}
        with self.lock:
            for name in held:
                if self.until.get(name, (False, 0))[0] is False:
                    self.recent.append(name)
                    self.until[name] = (True, now + self.SHOW_AT_LEAST)
            for name, (down, until) in list(self.until.items()):
                if down and name not in held:
                    self.until[name] = (False, until)
            self.pad = {**p, "buttons": set(p["buttons"])}

    def read(self):
        now = time.monotonic()
        with self.lock:
            active = {n for n, (down, until) in self.until.items() if down or now < until}
            return self.pad, active, list(self.recent)


class PadOutput:
    """Shows the input in the window and, while the controller is connected, as an Xbox pad."""
    KEEP = 60.0                                 # seconds the pad stays after the connection is lost

    def __init__(self, core, live, use_pad, problem):
        self.core, self.live, self.use_pad, self.problem = core, live, use_pad, problem
        self.pad, self.remove_at = None, 0.0

    def connected(self, yes):
        self.remove_at = 0.0 if yes else time.monotonic() + self.KEEP
        if yes and self.use_pad and self.pad is None:
            try:
                self.pad = self.core.XboxPad()
            except ImportError:
                self.problem("vgamepad is missing. Please run: py -m pip install vgamepad")
            except Exception as e:
                self.problem(f"No Xbox pad (is ViGEmBus installed?): {e}")

    def tick(self):
        if self.pad and self.remove_at and time.monotonic() > self.remove_at:
            self.pad = None                     # vgamepad unplugs the pad when it is deleted

    def send(self, p):
        self.live.send(p)
        if self.pad:
            try:
                self.pad.send(p)
            except Exception as e:
                self.pad = None
                self.problem(f"The Xbox pad stopped working (is ViGEmBus still installed?): {e}")


# ---------- Skins ----------
class SkinError(Exception):
    pass


def skin_names():
    """Folder name -> display name of all usable skins."""
    result = {}
    try:
        folders = sorted(p for p in SKIN_FOLDER.iterdir() if (p / "skin.json").is_file())
    except OSError:
        folders = []
    for folder in folders:
        try:
            result[folder.name] = read_skin(folder)["name"]
        except SkinError:
            pass
    return result


def read_skin(folder):
    """Read and check skin.json. See docs/skins.md for the format."""
    def number(v, low, high):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not low <= v <= high:
            raise SkinError(f"{v!r} is not a number from {low} to {high}")
        return v

    def point(v):
        if not isinstance(v, list) or len(v) != 2:
            raise SkinError(f"{v!r} is not a position")
        return number(v[0], 0, w), number(v[1], 0, h)

    def color(v):
        if not isinstance(v, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", v):
            raise SkinError(f"{v!r} is not a color like #1a2b3c")
        return v

    try:
        with open(folder / "skin.json", encoding="utf-8") as f:
            raw = json.loads(f.read(100_000))
        if not isinstance(raw["size"], list) or len(raw["size"]) != 2:
            raise SkinError("size needs width and height")
        w, h = (int(number(v, 200, 2000)) for v in raw["size"])
        skin = {"folder": folder, "name": str(raw["name"])[:40], "size": (w, h),
                **{k: color(raw[k]) for k in ("background", "text", "accent")},
                "buttons": {n: point(raw["buttons"][n]) for n in BUTTONS if n in raw["buttons"]},
                "sticks": {n: (point(raw["sticks"][n]["center"]), number(raw["sticks"][n]["travel"], 0, 200))
                           for n in ("left", "right") if n in raw["sticks"]},
                "empty": color(raw["triggers"]["empty"]), "full": color(raw["triggers"]["full"]), "triggers": {}}
        for n in ("LT", "RT"):
            if n in raw["triggers"]:
                box, direction = raw["triggers"][n]["box"], raw["triggers"][n].get("direction", "right")
                if not isinstance(box, list) or len(box) != 4 or direction not in ("left", "right", "up", "down"):
                    raise SkinError(f"trigger {n} needs a box and a direction")
                skin["triggers"][n] = (tuple(number(v, 0, 2000) for v in box), direction)
        return skin
    except SkinError as e:
        raise SkinError(f"{folder.name}: {e}") from None
    except KeyError as e:
        raise SkinError(f"{folder.name}: {e} is missing in skin.json") from None
    except (OSError, ValueError, TypeError, AttributeError, RecursionError) as e:
        raise SkinError(f"{folder.name}: {e}") from None


class ControllerView:
    """Draws a skin on a canvas and moves its parts."""

    def __init__(self, tk, canvas, skin, scale):
        self.canvas, self.items, self.shown = canvas, {}, {}
        folder = skin["folder"]
        # Double size on high-resolution screens, if there is room for it with title bar and taskbar
        two = scale >= 1.5 and skin["size"][1] * 2 + 130 * scale <= canvas.winfo_screenheight() \
            and skin["size"][0] * 2 <= canvas.winfo_screenwidth()
        self.f = 2 if two else 1

        def picture(name):
            """The @2x picture if the view has double size, otherwise the normal one."""
            try:
                if two and (folder / f"{name}@2x.png").is_file():
                    return tk.PhotoImage(master=canvas, file=str(folder / f"{name}@2x.png"))
                image = tk.PhotoImage(master=canvas, file=str(folder / f"{name}.png"))
                return image.zoom(2) if two else image
            except tk.TclError as e:
                raise SkinError(f"{folder.name}: {name}.png: {e}") from None

        # Load everything first: if a picture is broken, the previous skin stays
        base = picture("base")
        buttons = {n: picture(n) for n in skin["buttons"] if (folder / f"{n}.png").is_file()}
        stick = picture("stick") if skin["sticks"] else None
        stick_pressed = picture("stick-pressed") if (folder / "stick-pressed.png").is_file() else stick
        self.images = [base, stick, stick_pressed, *buttons.values()]    # Tk forgets pictures without a reference

        f = self.f
        canvas.delete("all")
        canvas.configure(width=skin["size"][0] * f, height=skin["size"][1] * f, background=skin["background"])
        self.triggers = {}
        for n, ((x, y, w, h), direction) in skin["triggers"].items():
            box = (x * f, y * f, (x + w) * f, (y + h) * f)
            canvas.create_rectangle(*box, fill=skin["empty"], width=0)
            self.triggers[n] = (canvas.create_rectangle(0, 0, 0, 0, fill=skin["full"], width=0, state="hidden"), box, direction)
        canvas.create_image(0, 0, image=base, anchor="nw")
        for n, (x, y) in skin["buttons"].items():
            if n in buttons:
                self.items[n] = canvas.create_image(x * f, y * f, image=buttons[n], state="hidden")
        self.sticks = {}
        for n, ((x, y), travel) in skin["sticks"].items():
            self.sticks[n] = (canvas.create_image(x * f, y * f, image=stick), x * f, y * f, travel * f, stick, stick_pressed)

    def show(self, pad, active):
        for n, item in self.items.items():
            self._change(item, "state", "normal" if n in active else "hidden")
        for n, value in (("LT", pad["lt"]), ("RT", pad["rt"])):
            if n in self.triggers:
                item, (a, b, c, d), direction = self.triggers[n]
                level = value / 255
                w, h = (c - a) * level, (d - b) * level
                box = {"right": (a, b, a + w, d), "left": (c - w, b, c, d), "up": (a, d - h, c, d), "down": (a, b, c, b + h)}[direction]
                self._change(item, "state", "normal" if value else "hidden")
                if self.shown.get((item, "box")) != box:
                    self.shown[(item, "box")] = box
                    self.canvas.coords(item, *box)
        for n, button in (("left", "L3"), ("right", "R3")):
            if n in self.sticks:
                item, x, y, travel, normal, pressed = self.sticks[n]
                sx, sy = pad[n]
                position = (round(x + sx / 32767 * travel), round(y - sy / 32767 * travel))
                if self.shown.get((item, "at")) != position:
                    self.shown[(item, "at")] = position
                    self.canvas.coords(item, *position)
                self._change(item, "image", pressed if button in active else normal)

    def _change(self, item, option, value):
        if self.shown.get((item, option)) != value:
            self.shown[(item, option)] = value
            self.canvas.itemconfigure(item, **{option: value})


# ---------- Windows: icon next to the clock ----------
def message_box(text, question=False):
    if not WINDOWS:
        print(text, file=sys.stderr)
        return False
    # Yes/No with a question mark or OK with an exclamation mark, always in front
    return ctypes.windll.user32.MessageBoxW(None, text, TITLE, (0x24 if question else 0x30) | 0x10000) == 6


if WINDOWS:
    import winreg
    from ctypes import wintypes as win

    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, win.HWND, win.UINT, win.WPARAM, win.LPARAM)

    class WindowClass(ctypes.Structure):
        _fields_ = [("style", win.UINT), ("proc", WNDPROC), ("a", ctypes.c_int), ("b", ctypes.c_int),
                    ("instance", win.HINSTANCE), ("icon", win.HICON), ("cursor", win.HANDLE), ("brush", win.HBRUSH),
                    ("menu", win.LPCWSTR), ("name", win.LPCWSTR)]

    class IconData(ctypes.Structure):
        _fields_ = [("size", win.DWORD), ("window", win.HWND), ("id", win.UINT), ("flags", win.UINT), ("message", win.UINT),
                    ("icon", win.HICON), ("tip", win.WCHAR * 128), ("state", win.DWORD), ("state_mask", win.DWORD),
                    ("info", win.WCHAR * 256), ("version", win.UINT), ("title", win.WCHAR * 64), ("info_flags", win.DWORD),
                    ("guid", ctypes.c_byte * 16), ("balloon_icon", win.HICON)]

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    for function, result, arguments in (
            (user32.DefWindowProcW, LRESULT, (win.HWND, win.UINT, win.WPARAM, win.LPARAM)),
            (user32.RegisterClassW, win.ATOM, (ctypes.POINTER(WindowClass),)),
            (user32.CreateWindowExW, win.HWND, (win.DWORD, win.LPCWSTR, win.LPCWSTR, win.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                              ctypes.c_int, win.HWND, win.HMENU, win.HINSTANCE, win.LPVOID)),
            (user32.DestroyWindow, win.BOOL, (win.HWND,)),
            (user32.LoadImageW, win.HANDLE, (win.HINSTANCE, win.LPCWSTR, win.UINT, ctypes.c_int, ctypes.c_int, win.UINT)),
            (user32.GetSystemMetrics, ctypes.c_int, (ctypes.c_int,)),
            (user32.RegisterWindowMessageW, win.UINT, (win.LPCWSTR,)),
            (user32.CreatePopupMenu, win.HMENU, ()),
            (user32.AppendMenuW, win.BOOL, (win.HMENU, win.UINT, ctypes.c_size_t, win.LPCWSTR)),
            (user32.SetMenuDefaultItem, win.BOOL, (win.HMENU, win.UINT, win.UINT)),
            (user32.TrackPopupMenu, ctypes.c_int, (win.HMENU, win.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, win.HWND, win.LPVOID)),
            (user32.DestroyMenu, win.BOOL, (win.HMENU,)),
            (user32.GetCursorPos, win.BOOL, (ctypes.POINTER(win.POINT),)),
            (user32.SetForegroundWindow, win.BOOL, (win.HWND,)),
            (user32.PostMessageW, win.BOOL, (win.HWND, win.UINT, win.WPARAM, win.LPARAM)),
            (user32.PostQuitMessage, None, (ctypes.c_int,)),
            (user32.GetMessageW, ctypes.c_int, (ctypes.POINTER(win.MSG), win.HWND, win.UINT, win.UINT)),
            (user32.TranslateMessage, win.BOOL, (ctypes.POINTER(win.MSG),)),
            (user32.DispatchMessageW, LRESULT, (ctypes.POINTER(win.MSG),)),
            (shell32.Shell_NotifyIconW, win.BOOL, (win.DWORD, ctypes.POINTER(IconData))),
            (kernel32.GetModuleHandleW, win.HMODULE, (win.LPCWSTR,)),
            (kernel32.CreateMutexW, win.HANDLE, (win.LPVOID, win.BOOL, win.LPCWSTR))):
        function.restype, function.argtypes = result, arguments

    CALLBACK, CLOSE = 0x8001, 0x0010                                    # WM_APP + 1, WM_CLOSE

    class TrayIcon(threading.Thread):
        """menu() returns [(text, action, checked)]; an action of None is a grey line, a text of None a separator."""

        def __init__(self, menu, default):
            super().__init__(name="tray", daemon=True)
            self.menu, self.default, self.window, self.ready = menu, default, None, threading.Event()
            self.icons, self.state, self.tip, self.works = {}, "offline", TITLE, False
            self.start()
            self.ready.wait(5)

        def run(self):
            try:
                self.proc = WNDPROC(self._message)                      # must stay alive as long as the window
                instance = kernel32.GetModuleHandleW(None)
                user32.RegisterClassW(WindowClass(proc=self.proc, instance=instance, name="EspOnFireTray"))
                self.taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")
                self.window = user32.CreateWindowExW(0, "EspOnFireTray", TITLE, 0, 0, 0, 0, 0, None, None, instance, None)
                size = user32.GetSystemMetrics(49)
                for name in ("offline", "waiting", "connected"):
                    self.icons[name] = user32.LoadImageW(None, str(FOLDER / "assets" / f"tray-{name}.ico"), 1, size, size, 0x10)
                self.works = bool(self.window) and self._send(0)
            finally:
                self.ready.set()
            message = win.MSG()
            while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(message))
                user32.DispatchMessageW(ctypes.byref(message))

        def _send(self, action, title="", info=""):                     # 0 add, 1 change, 2 remove
            data = IconData(size=ctypes.sizeof(IconData), window=self.window, id=1, flags=0x7 | (0x10 if info else 0),
                            message=CALLBACK, icon=self.icons.get(self.state), tip=self.tip[:127], title=title[:63],
                            info=info[:255], info_flags=0x11)           # information, without sound
            return bool(shell32.Shell_NotifyIconW(action, ctypes.byref(data)))

        def update(self, state, tip):
            if (state, tip) != (self.state, self.tip):
                self.state, self.tip = state, tip
                self._send(1)

        def notify(self, text):
            self._send(1, TITLE, text)

        def close(self):
            self._send(2)
            user32.PostMessageW(self.window, CLOSE, 0, 0)
            self.join(2)

        def _message(self, window, message, wparam, lparam):
            try:
                if message == CALLBACK:
                    if lparam & 0xFFFF in (0x0202, 0x0203):             # left click, double click
                        self.default()
                    elif lparam & 0xFFFF == 0x0205:                     # right click
                        self._popup()
                    return 0
                if message == self.taskbar_created:                     # Explorer was restarted
                    self._send(0)
                    return 0
                if message == CLOSE:
                    user32.DestroyWindow(window)
                    return 0
                if message == 0x0002:                                   # WM_DESTROY
                    user32.PostQuitMessage(0)
                    return 0
            except Exception:
                traceback.print_exc()
            return user32.DefWindowProcW(window, message, wparam, lparam)

        def _popup(self):
            menu, actions = user32.CreatePopupMenu(), []
            for text, action, checked in self.menu():
                if text is None:
                    user32.AppendMenuW(menu, 0x800, 0, None)
                    continue
                actions.append(action)
                user32.AppendMenuW(menu, (0x1 if action is None else 0) | (0x8 if checked else 0), len(actions),
                                   text.replace("&", "&&"))
                if action == self.default:
                    user32.SetMenuDefaultItem(menu, len(actions), 0)
            at = win.POINT()
            user32.GetCursorPos(ctypes.byref(at))
            user32.SetForegroundWindow(self.window)                     # otherwise the menu does not close by itself
            chosen = user32.TrackPopupMenu(menu, 0x0100 | 0x0002, at.x, at.y, 0, self.window, None)
            user32.PostMessageW(self.window, 0, 0, 0)
            user32.DestroyMenu(menu)
            if chosen:
                actions[chosen - 1]()

    RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

    def autostart_command(o):
        """The command for the Run key, with the options this instance was started with."""
        python = Path(sys.executable)
        if python.name.lower() == "python.exe" and python.with_name("pythonw.exe").is_file():
            python = python.with_name("pythonw.exe")
        # -P: do not import modules that happen to lie in the program folder
        return subprocess.list2cmdline(
            [str(python), *(["-P"] if sys.version_info >= (3, 11) else []), str(FOLDER / "esp_on_fire.py"), "--tray",
             *(["--port", o.port] if o.port else []), "--channel", str(o.channel),
             *(["--internal-antenna"] if o.internal_antenna else []),
             *(["--ignore-wake-press"] if o.ignore_wake_press else [])])

    def autostart_enabled(o):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                return winreg.QueryValueEx(key, TITLE)[0] == autostart_command(o)
        except OSError:
            return False

    def set_autostart(o, on):
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            if on:
                winreg.SetValueEx(key, TITLE, 0, winreg.REG_SZ, autostart_command(o))
            else:
                winreg.DeleteValue(key, TITLE)

    def only_instance():
        only_instance.mutex = kernel32.CreateMutexW(None, False, "Local\\EspOnFireTray")
        return ctypes.get_last_error() != 183                           # ERROR_ALREADY_EXISTS


# ---------- Putting it together ----------
class App:
    def __init__(self, core, options, tk):
        self.core, self.o, self.tk = core, options, tk
        self.live, self.jobs = Live(), queue.SimpleQueue()
        self.control, self.worker, self.tray, self.log = core.Control(options.pair), None, None, None
        self.control.event, self.control.tick = self.event, self.tick
        self.output = PadOutput(core, self.live, not (options.test or options.demo), self.problem)
        self.board = self.controller = self.stopped = False
        self.note = ""                                                  # last problem, shown in the window

        self.root = root = tk.Tk(className="esp_on_fire")
        root.withdraw()
        root.title(TITLE)
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self.hide)
        self.scale = root.winfo_fpixels("1i") / 96
        try:
            if WINDOWS:
                root.iconbitmap(str(FOLDER / "assets" / "esp_on_fire.ico"))
            else:
                self.window_icon = tk.PhotoImage(master=root, file=str(FOLDER / "assets" / "logo.png"))
                root.iconphoto(True, self.window_icon)
        except tk.TclError:
            pass
        family = "Segoe UI" if WINDOWS else "DejaVu Sans"
        self.top = tk.Frame(root, padx=12, pady=8)
        self.top.pack(fill="x")
        self.dot = tk.Label(self.top, text="\u25cf", font=(family, 13))
        self.dot.pack(side="left")
        self.status = tk.Label(self.top, font=(family, 11), anchor="w")
        self.status.pack(side="left", padx=6)
        self.skin_button = tk.Menubutton(self.top, font=(family, 10), relief="flat", padx=10, pady=3, cursor="hand2")
        self.skin_button.pack(side="right")
        self.skin_menu = tk.Menu(self.skin_button, tearoff=False, font=(family, 10), postcommand=self.fill_skin_menu)
        self.skin_button.configure(menu=self.skin_menu)
        self.canvas = tk.Canvas(root, highlightthickness=0, borderwidth=0)
        self.canvas.pack()
        self.bottom = tk.Frame(root, padx=12, pady=8)
        self.bottom.pack(fill="x")
        self.pressed = tk.Label(self.bottom, font=(family, 11, "bold"), anchor="w")
        self.pressed.pack(side="left")
        self.recent = tk.Label(self.bottom, font=(family, 11), anchor="e")
        self.recent.pack(side="right")
        self.hint = tk.Label(root, font=(family, 9), anchor="w", justify="left", padx=12, pady=6)

        self.view = None
        wanted = self.settings().get("skin")
        for name in dict.fromkeys([wanted if isinstance(wanted, str) else DEFAULT_SKIN, DEFAULT_SKIN, *skin_names()]):
            if self.load_skin(name, quiet=True):
                break
        if self.view is None:
            raise SkinError(f"There is no usable skin in {SKIN_FOLDER}.")

    # -- Called from other threads
    def post(self, job, *arguments):
        self.jobs.put((job, arguments))

    def event(self, kind, value):
        if kind == "controller":
            self.output.connected(value)
        self.post(self.set_state, kind, value)

    def tick(self):
        self.output.tick()

    @staticmethod
    def print(text):
        try:
            print(text, flush=True)                                     # does nothing with pythonw
        except (OSError, ValueError):                                   # closed console, characters it cannot show
            pass

    def report(self, text):
        self.print(text)
        self.log("# " + text)
        if text.startswith(PROBLEMS):
            self.problem(text, logged=True)
        elif text.startswith("[ESP] Pairing"):
            self.post(self.notify, text[6:])

    def problem(self, text, logged=False):
        if not logged:
            self.print(text)
            if self.log:
                self.log("# " + text)
        self.post(self.show_problem, text)

    # -- State
    def set_state(self, kind, value):
        setattr(self, kind, value)
        if value:
            self.note = ""
        self.refresh()

    def show_problem(self, text):
        self.note = text
        self.notify(text)
        self.refresh()

    def notify(self, text):
        if self.tray:
            self.tray.notify(text)

    def describe(self):
        if self.o.demo:
            return "connected", "Demo: simulated input"
        if self.controller:
            return "connected", "Controller connected"
        if self.board:
            return "waiting", "Waiting for the controller. Press Home."
        if self.worker is None:
            return "offline", "Not paired yet. Right-click the icon and choose \u201cPair controller\u201d."
        return "offline", "Stopped, see the log" if self.stopped else "No ESP32-C6 board found"

    def refresh(self):
        state, text = self.describe()
        self.dot.configure(foreground={"offline": "#8a8f98", "waiting": "#ff9a1f", "connected": "#35d07f"}[state])
        self.status.configure(text=text)
        if self.note:
            self.hint.configure(text=self.note, wraplength=self.canvas.winfo_reqwidth() - 24)
            self.hint.pack(fill="x")
        else:
            self.hint.pack_forget()
        if self.tray:
            self.tray.update(state, f"{TITLE}: {text}")

    # -- Window
    def show(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def hide(self):
        if self.tray:
            self.root.withdraw()
        else:
            self.quit()

    def draw(self):
        while True:
            try:
                job, arguments = self.jobs.get_nowait()
            except queue.Empty:
                break
            job(*arguments)
            if self.root is None:
                return
        visible = self.root.state() != "withdrawn"
        if visible:
            pad, active, recent = self.live.read()
            self.view.show(pad, active)
            names = [SHOWN_AS.get(n, n) for n in (*BUTTONS, "L3", "R3") if n in active]
            self.set_text(self.pressed, "Pressed:  " + "  ".join(names) if names else "Pressed:  \u2013")
            self.set_text(self.recent, "Last:  " + "  ".join(SHOWN_AS.get(n, n) for n in recent) if recent else "")
        self.root.after(16 if visible else 100, self.draw)

    @staticmethod
    def set_text(label, text):
        if label.cget("text") != text:
            label.configure(text=text)

    # -- Skins and settings
    def settings(self):
        try:
            with open(SETTINGS_FILE, encoding="utf-8") as f:
                data = json.loads(f.read(10_000))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError, RecursionError):
            return {}

    def load_skin(self, name, quiet=False):
        try:
            skin = read_skin(SKIN_FOLDER / name)
            self.view = ControllerView(self.tk, self.canvas, skin, self.scale)
        except SkinError as e:
            if not quiet:
                self.show_problem(f"Cannot load the skin {e}")
            return False
        self.skin = name
        back, text, accent = skin["background"], skin["text"], skin["accent"]
        for widget in (self.root, self.top, self.bottom):
            widget.configure(background=back)
        for widget in (self.dot, self.status, self.pressed, self.recent, self.hint):
            widget.configure(background=back, foreground=text)
        self.pressed.configure(foreground=accent)
        self.skin_button.configure(text=f"Skin: {skin['name']}  \u25be", background=back, foreground=accent,
                                   activebackground=accent, activeforeground=back)
        self.skin_menu.configure(background=back, foreground=text, activebackground=accent, activeforeground=back,
                                 selectcolor=accent)
        self.refresh()
        return True

    def choose_skin(self, name):
        self.note = ""
        if self.load_skin(name):
            self.save_settings()

    def save_settings(self):
        data = {**self.settings(), "skin": self.skin}
        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f)
        except OSError as e:
            self.show_problem(f"Cannot save the settings: {e.strerror}")

    def fill_skin_menu(self):
        self.skin_menu.delete(0, "end")
        self.skin_choice = self.tk.StringVar(master=self.root, value=self.skin)
        for folder, name in skin_names().items():
            self.skin_menu.add_radiobutton(label=name, value=folder, variable=self.skin_choice,
                                           command=lambda f=folder: self.choose_skin(f))
        self.skin_menu.add_separator()
        self.skin_menu.add_command(label="Open skins folder", command=lambda: self.open_path(SKIN_FOLDER))

    def open_path(self, path):
        try:
            if WINDOWS:
                os.startfile(path)
            else:
                subprocess.Popen(["xdg-open", str(path)])
        except OSError as e:
            self.show_problem(f"Cannot open {path}: {e.strerror}")

    # -- Menu of the icon. The actions run in its thread, so they only post jobs.
    def menu(self):
        def later(job, *arguments):
            return lambda: self.post(job, *arguments)
        return [(self.describe()[1], None, False), (None, None, False),
                ("Show controller", self.show_later, False),
                ("Pair controller\u2026", None if self.o.demo else later(self.pair), False),
                (None, None, False),
                ("Start with Windows", later(self.toggle_autostart), autostart_enabled(self.o)),
                ("Open log", None if self.o.demo else later(self.open_path, self.core.LOG_FILE), False),
                (None, None, False), ("Quit", later(self.quit), False)]

    def show_later(self):
        self.post(self.show)

    def toggle_autostart(self):
        try:
            set_autostart(self.o, not autostart_enabled(self.o))
        except OSError as e:
            self.show_problem(f"Cannot change the autostart: {e.strerror}")

    def pair(self):
        if self.worker is None:
            self.control.pair = True
            self.connect()
        elif not self.board:
            self.show_problem("Connect the ESP32-C6 board first, then pair the controller.")
            return
        else:
            self.control.pair = True
        self.notify("Hold the Home button on the controller for about 10 seconds.")

    # -- Connection
    def connect(self):
        """Start the connection. network.txt is only created when pairing."""
        try:
            network = self.core.read_network(self.control.pair)
        except SystemExit as e:
            message_box(str(e))
            return
        self.log = self.core.Log(self.core.LOG_FILE)
        self.log(f"# {TITLE} {self.core.__version__} with tray icon, Python {sys.version.split()[0]}")
        self.stopped = False
        self.worker = threading.Thread(target=self.work, args=(network,), name="connection", daemon=True)
        self.worker.start()
        self.refresh()

    def work(self, network):
        try:
            self.core.run(self.o, network, self.output, self.log, self.report, self.control)
        except Exception:
            self.log(traceback.format_exc())
            self.problem("The connection stopped because of an error. Please see the log.")
        self.stopped = True
        self.post(self.refresh)

    def demo(self):
        """Press everything in turn; for trying out skins without a controller."""
        t = time.monotonic() - self.started
        order = ("A", "B", "X", "Y", "LB", "RB", "UP", "RIGHT", "DOWN", "LEFT", "BACK", "GUIDE", "START", "L3", "R3")
        step = int(t / 0.45)
        pressed = {order[step % len(order)]} if t / 0.45 % 1 < 0.7 else set()
        if step // len(order) % 2:                                      # every other round two at a time
            pressed |= {order[(step + 4) % len(order)]} if pressed else set()
        def wave(speed, shift=0.0):
            return math.sin(t * speed + shift)
        self.live.send({"buttons": pressed, "left": (int(32767 * wave(1.7)), int(32767 * wave(1.7, 1.57))),
                        "right": (int(32767 * wave(1.1, 3)), int(32767 * wave(2.3))),
                        "lt": int(127 + 127 * wave(1.3)), "rt": int(127 + 127 * wave(0.9, 2))})
        self.root.after(16, self.demo)

    def run(self):
        if WINDOWS:
            tray = TrayIcon(self.menu, self.show_later)
            self.tray = tray if tray.works else None                    # without an icon the window stays open
        self.started = time.monotonic()
        if self.o.demo:
            self.demo()
        elif self.core.NETWORK_FILE.exists() or self.control.pair:
            self.connect()
        elif message_box("No controller has been paired in this folder yet.\n\nPair it now? Connect the ESP32-C6 board, "
                         "choose Yes and hold the Home button on the controller for about 10 seconds.\n\n"
                         "If it is already paired, choose No, quit and copy network.txt from your previous folder.", question=True):
            self.pair()
        if self.o.demo or not self.tray or not self.settings():         # first start: show what there is
            self.show()
            if not self.o.demo:
                self.save_settings()
        self.refresh()
        if self.o.duration:
            self.root.after(int(self.o.duration * 1000), self.quit)
        self.draw()
        self.root.mainloop()
        return 0

    def quit(self):
        self.control.stop = True
        if self.worker:
            self.worker.join(3)
        if self.log:
            self.log.close()
        if self.tray:
            self.tray.close()
        root, self.root = self.root, None
        root.destroy()


def main(core, options):
    if WINDOWS:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)              # sharp pictures on high-resolution screens
        except (AttributeError, OSError):
            pass
    try:
        import tkinter as tk
        if not options.demo:
            import serial  # noqa: F401
    except ImportError as e:
        if e.name == "serial":
            message_box("pyserial is missing. Please run:\npy -m pip install -r requirements.txt")
        else:
            message_box("Python was installed without Tk (tcl/tk and IDLE), which draws the window.\n"
                        "Run the Python installer again and add it, or use start.bat --test.")
        return 1
    if WINDOWS and not only_instance():
        message_box("ESP on Fire is already running. Look for its icon next to the clock.")
        return 1
    try:
        return App(core, options, tk).run()
    except (SkinError, tk.TclError) as e:
        message_box(str(e))
        return 1
