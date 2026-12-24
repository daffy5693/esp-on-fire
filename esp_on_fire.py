#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""ESP on Fire: use the Amazon Fire TV Game Controller (2nd gen) on a PC.

An ESP32-C6 on the USB port provides the Wi-Fi network. This program speaks the
Ozmo protocol (USB over Wi-Fi, Ethertype 0x892E) with the controller and shows
up in Windows as an Xbox 360 pad.

  py esp_on_fire.py --test --pair    pair the controller, print its input
  py esp_on_fire.py --test           print the input only
  py esp_on_fire.py                  act as an Xbox pad (ViGEmBus, vgamepad)
  py esp_on_fire.py --tray           the same with an icon next to the clock (tray.py)

Session flow and packet formats follow the former Linux driver ozwpan and
ozproto from https://github.com/satyrnidae/shieldd.
"""
import argparse
import importlib.util
import math
import os
import platform
import secrets
import signal
import string
import struct
import sys
import time
from collections import deque
from pathlib import Path

__version__ = "0.2.0"

ETHERTYPE = b"\x89\x2e"
ACK, ISOC, MORE, ACK_REQUESTED, VERSION = 0x10, 0x20, 0x40, 0x80, 0x04
CONNECT_REQ, CONNECT_RSP, DISCONNECT, APP_DATA = 0x06, 0x07, 0x08, 0x31
USB = 1
GET_REPORT = [struct.pack("<BBHH", 0xA1, 1, 0x0100 | n, 0) for n in (1, 2)]

FOLDER = Path(__file__).resolve().parent         # independent of where the program is started from
NETWORK_FILE = FOLDER / "network.txt"
LOG_FILE = FOLDER / "esp_on_fire.log"
MAX_PAYLOAD = 1600                               # largest payload of a USB frame
MAX_WAITING = 2000                               # frames, about half a minute of input
FIRMWARE = b"esp_on_fire 2 "         # name and USB interface version the firmware must report
FIRMWARE_VERSION = "0.1.1"           # version of bin/esp_on_fire.bin that belongs to this program


# ---------- ESP32-C6 on the USB port ----------
def printable(data):
    """Text from the board without control characters, which a terminal might act on."""
    return "".join(chr(c) if 32 <= c < 127 else "?" for c in data[:200])


def create_network():
    # 02 marks a locally administered address, so it cannot clash with real hardware
    bssid = bytes([0x02]) + secrets.token_bytes(5)
    passphrase = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(16))
    # "x" never overwrites an existing file; 0o600 keeps other users out where the system supports it
    with open(NETWORK_FILE, "x", encoding="ascii", opener=lambda p, flags: os.open(p, flags, 0o600)) as f:
        f.write(f"DIRECT-FC-Gamepad\n{passphrase}\n{bssid.hex(':')}\n")
    print(f"Created {NETWORK_FILE}. Keep this file, the controller only connects with it.")


def read_network(pair):
    """Return SSID, passphrase and BSSID. The controller remembers all three."""
    try:
        if not NETWORK_FILE.exists():
            if not pair:
                # A new file would be useless without pairing and easily mistaken for the right one
                sys.exit(f"There is no {NETWORK_FILE.name} in {FOLDER}.\n"
                         "If your controller is already paired, copy the file from the folder you used before.\n"
                         "Otherwise pair it now: py esp_on_fire.py --test --pair")
            create_network()
        with open(NETWORK_FILE, encoding="ascii") as f:
            ssid, passphrase, bssid = f.read(1000).split()
        bssid = bytes.fromhex(bssid.replace(":", ""))
        if len(bssid) != 6 or bssid[0] & 1 or not 8 <= len(passphrase) <= 63 or len(ssid) > 32:
            raise ValueError
    except ValueError:
        sys.exit(f"{NETWORK_FILE.name} is invalid. It needs SSID, passphrase and BSSID on one line each.")
    except OSError as e:
        sys.exit(f"Cannot use {NETWORK_FILE.name}: {e.strerror}")
    return ssid.encode(), passphrase.encode(), bssid


def checksum(data):
    """Fletcher-16, little endian."""
    a = b = 0
    for x in data:
        a = (a + x) % 255
        b = (b + a) % 255
    return struct.pack("<H", b << 8 | a)


class EspLink:
    """Exchanges Ethernet frames with the controller through the ESP32-C6."""

    def __init__(self, port, network, report, external_antenna=True, channel=6):
        import serial
        self.name = port
        self.text = f"ESP32-C6 on {port}"
        self.report, self.network_on, self.version_checked = report, False, False
        self.buffer, self.last_error, self.frames = bytearray(), "", deque()
        ssid, passphrase, bssid = network
        self.config = (bytes([external_antenna, channel]) + bssid + bytes([len(ssid)]) + ssid
                       + bytes([len(passphrase)]) + passphrase)
        self.ready, self.asked, self.heard = False, 0.0, time.monotonic()
        self.serial = serial.Serial(None, 115200, timeout=0, write_timeout=1)
        self.serial.dtr = self.serial.rts = False       # otherwise opening the port resets the chip
        self.serial.port = port
        self.serial.open()
        try:
            # A network left over from a crash may have other settings. The board may also still
            # hold old data for us, so ignore everything until it confirms that the network is off.
            self._write(b"S")
            deadline = time.monotonic() + 4
            while not self.ready:
                self._poll()
                if time.monotonic() > deadline:
                    raise OSError("no answer. Is the ESP on Fire firmware flashed?")
                time.sleep(0.02)
        except OSError:
            self.close()
            raise

    def _write(self, kind, payload=b""):
        if len(payload) > MAX_PAYLOAD:
            raise OSError("frame too long")
        body = kind + struct.pack("<H", len(payload)) + payload
        self.serial.write(b"\xa5\x5a" + body + checksum(body))

    def _poll(self):
        now = time.monotonic()
        if now - self.asked > (3 if self.ready else 0.5):
            self.asked = now
            self._write(b"P")
        new = self.serial.read(self.serial.in_waiting or 0)
        if new:
            self.buffer += new
            self._parse(now)
        if self.ready and now - self.heard > 10:
            raise OSError("stopped answering")

    def _parse(self, now):
        b = self.buffer
        while True:
            i = b.find(b"\xa5\x5a")
            if i < 0:
                del b[:max(0, len(b) - 1)]      # the last byte may start a frame
                return
            del b[:i]
            if len(b) < 5:
                return
            n = b[3] | b[4] << 8
            if n > MAX_PAYLOAD:
                del b[:2]
                continue
            if len(b) < n + 7:
                return
            if bytes(b[5 + n:7 + n]) != checksum(b[2:5 + n]):
                del b[:2]
                continue
            kind, payload = b[2], bytes(b[5:5 + n])
            del b[:n + 7]
            self.heard = now
            if not self.ready and kind != ord("P"):
                continue
            if kind == ord("R"):
                if len(self.frames) >= MAX_WAITING:
                    raise OSError("too many packets waiting")
                self.frames.append(payload)
            elif kind == ord("L"):
                self.report("[ESP] " + printable(payload))
            elif kind == ord("V"):
                self._check_version(printable(payload))
            elif kind == ord("P"):
                self._status(payload)

    def _status(self, payload):
        if not payload.startswith(FIRMWARE):
            raise OSError(f"unsupported firmware ({printable(payload)}). "
                          "Please flash bin/esp_on_fire.bin.")
        self.network_on = payload == FIRMWARE + b"on"
        if self.network_on and not self.ready:  # left over from before
            return
        self.ready = True
        if not self.network_on:                 # just powered up or restarted
            self._write(b"V")
            self._write(b"C", self.config)
        elif not self.version_checked:          # firmware before 0.1.1 does not answer to V
            self._check_version("")

    def _check_version(self, version):
        if self.version_checked:
            return
        self.version_checked = True
        self.report(f"[ESP] Firmware {version or 'older than 0.1.1'}")
        try:
            outdated = [int(n) for n in version.split(".")] < [int(n) for n in FIRMWARE_VERSION.split(".")]
        except ValueError:
            outdated = True
        if outdated:
            self.report(f"The firmware on the board is outdated, this program comes with {FIRMWARE_VERSION}. "
                        "To update it, quit and run:\n"
                        "  py -m esptool --chip esp32c6 write_flash 0x0 bin/esp_on_fire.bin")

    def open_pairing(self):
        self._write(b"W")

    def read(self):
        self._poll()
        return self.frames.popleft() if self.frames else None

    def send(self, frame):
        try:
            self._write(b"T", frame.ljust(60, b"\0"))
            return True
        except OSError as e:
            self.last_error = str(e)
            return False

    def close(self):
        try:
            self._write(b"S")
            # Not flush(): on Windows it waits forever if the board hangs
            deadline = time.monotonic() + 0.3
            while self.serial.out_waiting and time.monotonic() < deadline:
                time.sleep(0.01)
        except OSError:
            pass
        try:
            self.serial.close()
        except OSError:
            pass


def esp_ports():
    from serial.tools import list_ports
    return [p.device for p in list_ports.comports() if (p.vid, p.pid) == (0x303A, 0x1001)]


# ---------- Ozmo protocol, PC side ----------
class Host:
    """Consumes Ozmo packets and produces replies in `out`. Does no I/O itself."""

    def __init__(self, report, on_input):
        self.report, self.on_input = report, on_input
        self.last_session = 0
        self.active = False
        self.unknown_seen = False
        self.attempts = 0           # sessions in a row without any reply to our requests
        self.out = []

    def new_session(self, request, number):
        self.last_session = self.last_session % 255 + 1
        self.session, self.active = self.last_session, True
        self.mode = request[0]
        self.max_tx = min(request[25] * 16 or 760, MAX_PAYLOAD - 14)
        self.trigger = self.last_rx = number
        self.tx_number = 0
        self.unacked, self.queue = deque(), deque()
        self.usb_tx = self.usb_rx = 0
        self.step, self.request_id, self.sent_at = 0, 0, 0.0
        self.tries, self.done, self.done_at, self.failed = 0, False, 0.0, []
        self.streaming, self.polling, self.poll_count = False, False, 0
        self.attempts += 1
        if self.attempts == 1:
            self.report("Controller opened a session, setting it up ...")

    # -- Sending
    def usb(self, kind, payload):
        if len(self.queue) >= 32:               # the controller stopped asking, do not pile up requests
            return
        self.queue.append(bytes([APP_DATA, 4 + len(payload), USB, self.usb_tx, kind, self.request_id]) + payload)
        self.usb_tx = self.usb_tx + 1 if self.usb_tx < 255 else 1

    def reply(self):
        while len(self.unacked) < 4 and self.queue:
            body = self.queue.popleft()
            while self.queue and 6 + len(body) + len(self.queue[0]) <= self.max_tx:
                body += self.queue.popleft()
            self.tx_number = self.tx_number + 1 & 0xFFFFFFFF
            self.unacked.append((self.tx_number, body))
        if not self.unacked:
            self.tx_number = self.tx_number + 1 & 0xFFFFFFFF
            self.unacked.append((self.tx_number, b""))
        for i, (number, body) in enumerate(self.unacked):
            control = VERSION | ACK_REQUESTED | (MORE if i < len(self.unacked) - 1 else 0)
            self.out.append(struct.pack("<BBI", control, self.trigger & 255, number) + body)

    # -- Setup, the way Linux initialises a USB device
    def steps(self):
        def descriptor(kind, size, request_type=0x80, offset=0):
            return 1, struct.pack("<HHBBHB", offset, size, request_type, kind, 0, 0)
        return [
            ("Device descriptor", *descriptor(1, 18)),
            ("Configuration", *descriptor(2, 200)),
            ("Configuration, rest", *descriptor(2, 22, offset=200)),
            ("Activate", 3, b"\x01"),
            ("Set idle", 7, struct.pack("<BBHH", 0x21, 0x0A, 0, 0)),
            ("Report descriptor", *descriptor(0x22, 200, 0x81)),
            ("Report descriptor, rest", *descriptor(0x22, 12, 0x81, 200)),
            # Without these two requests the controller never sends any input
            ("Button state", 7, GET_REPORT[0]),
            ("Media button state", 7, GET_REPORT[1]),
            ("Headphones off", 5, b"\x02\x00"),
            ("Microphone off", 5, b"\x03\x00"),
            ("LED 1", 7, struct.pack("<BBHH", 0x21, 0x09, 0x0201, 0) + b"\x01\x01"),
        ]

    def set_up(self, now):
        if not self.active or self.done:
            return
        steps = self.steps()
        if self.step >= len(steps):
            self.done, self.done_at = True, now
            if self.failed:
                self.report(f"Setup finished, but not everything worked: {', '.join(self.failed)}. "
                            "If there is no input, press Home again or restart the program.")
            else:
                self.report("Setup complete. Press some buttons.")
            return
        if self.sent_at and now - self.sent_at < 2:
            return
        name, kind, payload = steps[self.step]
        if self.tries >= 3:
            self.report(f"  {name}: no reply, skipping")
            self.failed.append(name)
            self.next_step()
            return self.set_up(now)
        self.tries += 1
        self.sent_at = now
        self.request_id = self.request_id % 255 + 1
        self.usb(kind, payload)

    def poll_input(self, now):
        """Fallback: ask for the button state if the controller sends nothing by itself."""
        if not self.active or not self.done or self.streaming or now - self.done_at < 12:
            return
        if not self.polling:
            self.polling, self.sent_at = True, 0.0
            self.report("No input so far, polling the button state now. Keep pressing buttons.")
        if self.sent_at and now - self.sent_at < 0.5:
            return
        self.poll_count += 1
        self.sent_at = now
        self.request_id = self.request_id % 255 + 1
        self.usb(7, GET_REPORT[self.poll_count % 4 == 0])

    def next_step(self):
        self.step, self.sent_at, self.tries = self.step + 1, 0.0, 0

    # -- Receiving
    def receive(self, data):
        if len(data) < 6 or (data[0] & 0x0C) != VERSION:
            return
        control, acked, number = struct.unpack_from("<BBI", data)
        duplicate = False
        if self.active:
            duplicate = number == self.last_rx
            self.last_rx = number
            if not duplicate and self.mode & 0x0F == 1:
                if control & ACK:
                    while self.unacked and (acked - self.unacked[0][0]) & 255 <= 127:
                        self.unacked.popleft()
                if control & ACK_REQUESTED:
                    self.trigger = number
                    # Every trigger gets a reply, except a new connection request
                    if len(data) <= 6 or data[6] != CONNECT_REQ:
                        self.reply()
        if control & ISOC:
            return
        i = 6
        while i + 2 <= len(data) and data[i]:
            kind, size = data[i], data[i + 1]
            body = data[i + 2:i + 2 + size]
            if len(body) < size:
                break
            i += 2 + size
            if kind == CONNECT_REQ and size >= 29:
                self.connect(body, number)
            elif not self.active:
                continue
            elif kind == DISCONNECT:
                self.active = False
                self.on_input(None)
                return
            elif kind == APP_DATA and not duplicate and size >= 3 and body[0] == USB:
                sequence = body[1]
                if sequence == 0 or (self.usb_rx - sequence) & 0x80:
                    self.usb_rx = sequence
                    self.usb_message(body[2], body[3:])

    def connect(self, request, number):
        if self.active and request[18] == self.session:
            self.mode, self.trigger = request[0], number
        else:
            self.new_session(request, number)
        services = struct.unpack_from("<H", request, 23)[0] & 0x12
        body = struct.pack("<BB3xBH4x", request[0], 0, self.session, services)
        self.out.append(struct.pack("<BBI", VERSION, number & 255, 0) + bytes([CONNECT_RSP, 12]) + body)

    def usb_message(self, kind, d):
        self.attempts = 0
        if kind == 23 and len(d) >= 3:                                  # endpoint data
            # Like ozwpan, look at the endpoint number only, not at the direction bit
            if d[0] & 0x0F and d[1] & 0x0F == 1 and d[2]:
                if not self.streaming:
                    self.streaming = True
                    self.report("The controller is sending input.")
                for j in range(3, len(d) - d[2] + 1, d[2]):
                    self.on_input(d[j:j + d[2]])
            elif not self.unknown_seen:
                self.unknown_seen = True
                self.report("Input data in an unknown format: " + d.hex())
            return
        if not d or d[0] != self.request_id or not self.sent_at:
            return
        if self.done:
            if self.polling and kind == 8:
                self.sent_at = 0.0
                if len(d) > 2 and d[1] == 0:
                    self.on_input(d[2:])
            return
        name, request_kind, _ = self.steps()[self.step]
        if kind != request_kind + 1:            # reply to something else
            return
        extra = ""
        if kind == 2 and len(d) >= 6:                                   # descriptor
            status, body = d[5], d[6:]
            if self.step == 0 and len(body) >= 12:
                extra = " USB ID %04x:%04x" % struct.unpack_from("<HH", body, 8)
        elif len(d) >= 2:
            status = d[1]
            if kind == 8 and len(d) > 2:
                extra = " " + d[2:].hex()
        else:
            return
        if status:
            self.failed.append(name)
        self.report(f"  {name}: {'ok' if status == 0 else f'rejected (code {status})'}{extra}")
        self.next_step()


# ---------- Input ----------
BUTTONS = {0: "A", 1: "B", 3: "X", 4: "Y", 6: "LB", 7: "RB", 13: "L3", 14: "R3",
           10: "BACK", 11: "START", 12: "GUIDE"}
DPAD = {1: ("UP",), 2: ("UP", "RIGHT"), 3: ("RIGHT",), 4: ("RIGHT", "DOWN"),
        5: ("DOWN",), 6: ("DOWN", "LEFT"), 7: ("LEFT",), 8: ("LEFT", "UP")}
MEDIA = {0: "GUIDE", 1: "BACK", 2: "START"}         # Home, Back, Menu


class InputState:
    def __init__(self):
        self.clear()

    def clear(self):
        self.axes, self.buttons, self.media, self.battery = (0, 0, 0, 0, 0, 0), set(), set(), None

    def update(self, r):
        """Apply a HID report; returns True if it is a known one."""
        if len(r) >= 11 and r[0] == 1:
            self.axes = struct.unpack_from("<4b2B", r, 1)
            bits = r[7] | r[8] << 8
            self.buttons = {n for b, n in BUTTONS.items() if bits >> b & 1} | set(DPAD.get(r[9] & 15, ()))
            self.battery = r[10]
            return True
        if len(r) >= 3 and r[0] == 2:
            self.media = {n for b, n in MEDIA.items() if r[1] >> b & 1}
            return True
        return False

    def pad(self):
        def scale(v):
            return max(-32767, min(32767, round(v * 32767 / 127)))
        x, y, z, rz, gas, brake = self.axes
        return {"buttons": self.buttons | self.media, "left": (scale(x), -scale(y)),
                "right": (scale(z), -scale(rz)), "lt": brake, "rt": gas}


class WakePressFilter:
    """Swallows Home during the first seconds of a connection, until it is released."""
    SECONDS = 3.0

    def __init__(self):
        self.blocking, self.held, self.until = False, False, 0.0

    def connected(self, now):
        self.blocking, self.until = True, now + self.SECONDS

    def __call__(self, p, now):
        if not self.blocking:
            return p
        if "GUIDE" not in p["buttons"]:
            self.blocking, self.held = now < self.until, False
            return p
        # A press that starts after the deadline is not the wake-up press
        if now >= self.until and not self.held:
            self.blocking = False
            return p
        self.held = True
        return {**p, "buttons": p["buttons"] - {"GUIDE"}}


class Printer:
    last = None

    def send(self, p):
        text = f"L{p['left']} R{p['right']} LT={p['lt']} RT={p['rt']} {' '.join(sorted(p['buttons']))}"
        if text != self.last:
            print(text, flush=True)
            self.last = text


class XboxPad:
    def __init__(self):
        import vgamepad as vg
        b = vg.XUSB_BUTTON
        self.codes = {
            "A": b.XUSB_GAMEPAD_A, "B": b.XUSB_GAMEPAD_B, "X": b.XUSB_GAMEPAD_X, "Y": b.XUSB_GAMEPAD_Y,
            "LB": b.XUSB_GAMEPAD_LEFT_SHOULDER, "RB": b.XUSB_GAMEPAD_RIGHT_SHOULDER,
            "L3": b.XUSB_GAMEPAD_LEFT_THUMB, "R3": b.XUSB_GAMEPAD_RIGHT_THUMB,
            "BACK": b.XUSB_GAMEPAD_BACK, "START": b.XUSB_GAMEPAD_START, "GUIDE": b.XUSB_GAMEPAD_GUIDE,
            "UP": b.XUSB_GAMEPAD_DPAD_UP, "DOWN": b.XUSB_GAMEPAD_DPAD_DOWN,
            "LEFT": b.XUSB_GAMEPAD_DPAD_LEFT, "RIGHT": b.XUSB_GAMEPAD_DPAD_RIGHT,
        }
        self.pad = vg.VX360Gamepad()

    def send(self, p):
        for name, code in self.codes.items():
            (self.pad.press_button if name in p["buttons"] else self.pad.release_button)(button=code)
        self.pad.left_joystick(x_value=p["left"][0], y_value=p["left"][1])
        self.pad.right_joystick(x_value=p["right"][0], y_value=p["right"][1])
        self.pad.left_trigger(value=p["lt"])
        self.pad.right_trigger(value=p["rt"])
        self.pad.update()


# ---------- Main program ----------
class OutputError(Exception):
    pass


class Log:
    """Writes the log file. Problems with the file never stop the program."""
    MAX_PACKETS, MAX_MESSAGES = 20000, 5000

    def __init__(self, path):
        self.f, self.start, self.packets, self.messages = None, time.monotonic(), 0, 0
        try:
            self.f = open(path, "w", encoding="utf-8")
        except OSError as e:
            print(f"No log file: {e.strerror}")

    def __call__(self, text):
        """Log a message."""
        if self.messages < self.MAX_MESSAGES:
            self.messages += 1
            self._write(text, flush=True)

    def packet(self, text):
        """Log packet contents; limited separately so that messages still fit in later."""
        if self.packets < self.MAX_PACKETS:
            self.packets += 1
            self._write(text)
            if self.packets == self.MAX_PACKETS:
                self("# Packet limit reached, only messages from here on")

    def _write(self, text, flush=False):
        if self.f:
            try:
                self.f.write(f"{time.monotonic() - self.start:9.4f} {text}\n")
                if flush:
                    self.f.flush()
            except OSError:
                self.close()

    def close(self):
        f, self.f = self.f, None
        try:
            if f:
                f.close()
        except OSError:
            pass


class Control:
    """Connects the main loop with whoever started it: the console or the tray icon."""

    def __init__(self, pair=False):
        self.pair, self.stop = pair, False      # requests to the main loop, may be set at any time

    def event(self, kind, value):
        """kind is "board" or "controller", value whether it is connected."""

    def tick(self):
        """Called in every round of the main loop."""


def parse_arguments():
    a = argparse.ArgumentParser(description="Use the Amazon Fire TV Game Controller (2nd gen) on a PC")
    a.add_argument("--version", action="version", version=f"ESP on Fire {__version__}")
    a.add_argument("--tray", action="store_true", help="run with an icon next to the clock and a controller window")
    a.add_argument("--demo", action="store_true", help="show the controller window with simulated input, no hardware needed")
    a.add_argument("--test", action="store_true", help="print the input instead of creating an Xbox pad")
    a.add_argument("--pair", action="store_true", help="pair the controller (WPS push button)")
    a.add_argument("--port", metavar="COMx", help="serial port of the ESP32-C6, found automatically by default")
    a.add_argument("--channel", type=int, default=6, choices=range(1, 12), metavar="1-11",
                   help="Wi-Fi channel, default 6")
    a.add_argument("--internal-antenna", action="store_true", help="use the built-in instead of the external antenna")
    a.add_argument("--ignore-wake-press", action="store_true",
                   help="do not pass on the Home press that wakes the controller")
    a.add_argument("--duration", type=float, default=0, metavar="S", help="stop after S seconds")
    o = a.parse_args()
    if not math.isfinite(o.duration) or o.duration < 0:
        a.error("--duration needs a number of seconds")
    return o


def run(o, network, output, log, report, control):
    """Connect to board and controller until stopped. Returns False if the output failed."""
    state, count = InputState(), {"packets": 0, "reports": 0}
    wake_filter = WakePressFilter() if o.ignore_wake_press else None

    def on_input(r):
        if r is None:
            state.clear()
        else:
            count["reports"] += 1
            if not state.update(r):
                log.packet("unknown report " + r.hex())
                if count["reports"] <= 3:
                    report("Unknown report: " + r.hex())
                return
        p = state.pad()
        try:
            output.send(wake_filter(p, time.monotonic()) if wake_filter else p)
        except Exception as e:                  # vgamepad raises various types if the driver has a problem
            raise OutputError(e) from e

    def find_ports():
        """The one board to use. The credentials must not go to several devices."""
        if o.port:
            return [o.port]
        try:
            ports = esp_ports()
        except OSError as e:
            if "search" not in reported:
                reported.add("search")
                report(f"Cannot search for serial ports: {e}")
            return []
        if len(ports) > 1:
            if "several" not in reported:
                reported.add("several")
                report(f"Found several ESP32 boards ({', '.join(ports)}). Please choose one, "
                       f"for example with --port {ports[0]}")
            return []
        return ports

    host = Host(report, on_input)
    links, reported, blocked, link, peer, own = {}, set(), set(), None, None, None
    searched = hinted = last_packet = blocked_until = 0.0
    start, silent, failed = time.monotonic(), True, False

    try:
        while not control.stop and (not o.duration or time.monotonic() - start < o.duration):
            now = time.monotonic()
            control.tick()
            if link is None and now - searched > 3:
                searched = now
                for port in find_ports() if not links else []:
                    try:
                        links[port] = EspLink(port, network, report, not o.internal_antenna, o.channel)
                        log(f"# opened: {port}")
                        control.event("board", True)
                    except OSError as e:
                        if port not in reported:
                            reported.add(port)
                            report(f"Cannot use {port}: {e}")
                if now - hinted > 15:
                    hinted = now
                    if not links:
                        report("No usable ESP32-C6. Is it connected with a USB data cable?")
                    elif o.pair:
                        report("Hold the Home button on the controller for about 10 seconds.")
                    else:
                        report("Waiting for the controller. Press the Home button briefly.")
            busy = False
            # Always drain every link, otherwise stale packets would show up later
            for l in list(links.values()):
                try:
                    frame = l.read()
                    if control.pair and l.network_on:
                        control.pair = False    # once per request, even if the board restarts
                        l.open_pairing()
                except OSError as e:
                    report(f"Lost {l.text} ({e})")
                    l.close()
                    links.pop(l.name, None)
                    control.event("board", False)
                    if link is l:
                        link, host.active = None, False
                        peer = own = None
                        on_input(None)
                        control.event("controller", False)
                    continue
                if not frame or frame[12:14] != ETHERTYPE or frame[6:12] == own or link not in (None, l):
                    continue
                if peer and frame[6:12] != peer:
                    continue
                # Only a sender that asks for a session is a controller, not our own packets
                if link is None and (l.name in blocked or frame[20:21] != bytes([CONNECT_REQ])):
                    continue
                busy = True
                if link is None:
                    link, own, peer = l, frame[:6], frame[6:12]
                    if wake_filter:
                        wake_filter.connected(now)
                    report(f"Found controller {peer.hex(':')} via {l.text}")
                    control.event("controller", True)
                last_packet, silent = now, False
                count["packets"] += 1
                log.packet("< " + frame[14:].hex())
                session = host.last_session
                host.receive(frame[14:])
                if wake_filter and host.last_session != session:
                    wake_filter.connected(now)
                host.set_up(now)
                host.poll_input(now)
                for payload in host.out:
                    ok = link.send(peer + own + ETHERTYPE + payload)
                    log.packet(("> " if ok else "> FAILED ") + payload.hex())
                    if not ok:
                        report("Sending failed: " + link.last_error)
                host.out.clear()
                if host.attempts >= 8:
                    report(f"No reply to our packets via {l.text}, trying again.")
                    blocked.add(l.name)
                    if blocked >= set(links):
                        blocked.clear()
                    on_input(None)
                    control.event("controller", False)
                    link, peer, own, host.active, host.attempts = None, None, None, False, 0
                    blocked_until = now + 5
                    break
            if blocked and link is None and now > blocked_until:
                blocked.clear()
            if link and not silent and now - last_packet > 4:
                silent = True
                on_input(None)
                control.event("controller", False)
                report("Controller is asleep or disconnected. Press Home to wake it up.")
                link, peer, own = None, None, None
            if not busy:
                time.sleep(0.0005 if link else 0.005)
    except KeyboardInterrupt:
        pass
    except OutputError as e:
        failed = True
        report(f"The virtual pad stopped working (is ViGEmBus still installed?): {e}")
    finally:
        # Each step on its own, so that the network goes down whatever happens before
        try:
            on_input(None)
        except OutputError:
            pass
        for l in links.values():
            l.close()
        report(f"Stopped: {count['packets']} packets, {count['reports']} input reports.")
        control.event("board", False)
    return not failed


def load_tray():
    """Load tray.py from this folder; start.bat removes the folder from the module search path."""
    spec = importlib.util.spec_from_file_location("esp_on_fire_tray", FOLDER / "tray.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    o = parse_arguments()
    if o.tray or o.demo:
        return load_tray().main(sys.modules[__name__], o)
    try:
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    try:
        import serial  # noqa: F401
    except ImportError:
        sys.exit("pyserial is missing. Please run: py -m pip install pyserial")
    network = read_network(o.pair)
    log = Log(LOG_FILE)
    log(f"# ESP on Fire {__version__}, Python {platform.python_version()}, {platform.platform()}")

    def report(text):
        try:
            print(text, flush=True)
        except OSError:                         # for example a closed pipe
            pass
        log("# " + text)

    try:
        output = Printer() if o.test else XboxPad()
    except ImportError:
        sys.exit("vgamepad is missing. Please run: py -m pip install vgamepad")
    except Exception as e:
        sys.exit(f"Could not create the virtual pad (is ViGEmBus installed?): {e}")

    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    print(f"ESP on Fire {__version__}. Press Ctrl+C to quit. Log file: {LOG_FILE.name}")
    ok = run(o, network, output, log, report, Control(o.pair))
    log.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
