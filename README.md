<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.png">
    <img src="assets/logo.png" alt="ESP on Fire logo: a burning gamepad with an ESP32 module" width="280">
  </picture>
</p>

# ESP on Fire

Use the discontinued **Amazon Fire TV Game Controller (2nd generation, 2015)** as
an Xbox 360 pad on Windows, for example with Amazon Luna or Steam. An
**ESP32-C6** board on the USB port acts as the receiver. No Fire TV
device is needed.

The controller looks like a Bluetooth pad, but it is not one: it speaks *USB over
Wi-Fi* using the Ozmo protocol (Ethertype `0x892E`). Windows does not know this
protocol, and the Linux driver `ozwpan` has been removed from the kernel. This
project replaces both.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-dark.svg">
    <img src="assets/architecture.svg" alt="Architecture: the controller talks to the ESP32-C6 over 2.4 GHz Wi-Fi. The board forwards the packets over USB to the Windows PC, where esp_on_fire.py decodes them and ViGEmBus presents an Xbox 360 pad to games." width="100%">
  </picture>
</p>

<p align="center">
  <img src="assets/skins.png" alt="The controller window with the skins Neutral, Cyberpunk Neon, Steampunk Gold and Mystery Dark; pressed buttons light up" width="100%">
</p>

## Contents

- [Requirements](#requirements)
- [Setup](#setup)
- [Usage](#usage)
- [Button mapping](#button-mapping)
- [Status and limitations](#status-and-limitations)
- [Files](#files)
- [AI disclosure](#ai-disclosure)
- [License and credits](#license-and-credits)

More detail in `docs`:

| Page | Topic |
|---|---|
| [Architecture](docs/architecture.md) | who does what, session flow, design decisions |
| [Network credentials](docs/network-credentials.md) | what `network.txt` contains and where the values come from |
| [Radio protocol](docs/radio-protocol.md) | pairing, Ozmo packets, setup, input reports |
| [USB framing](docs/usb-framing.md) | format between ESP32-C6 and PC |
| [Skins](docs/skins.md) | changing the look of the controller window, making your own |
| [Troubleshooting](docs/troubleshooting.md) | messages, causes, fixes |
| [Development](docs/development.md) | building the firmware, lessons learned, open items |

## Requirements

**Hardware**

- Amazon Fire TV Game Controller, 2nd generation (USB ID `1949:0406`)
- an ESP32-C6 board with at least 4 MB flash whose USB port is connected to the native
  USB of the chip. Tested with the Seeed Studio XIAO ESP32-C6 and an external antenna;
  for other boards see [Using another board](docs/architecture.md#using-another-board)
- a USB cable with data lines, not a charge-only cable

**Software on the Windows PC**

- Python 3.10 or newer, with Tk (part of the normal installer: "tcl/tk and IDLE")
- [ViGEmBus 1.22.0](https://github.com/nefarius/ViGEmBus/releases/tag/v1.22.0) for the
  virtual Xbox pad. **Install it first and use this version.** Older installers contain an
  updater that contacts a domain the author no longer controls. If an older version is
  installed, run the 1.22.0 setup; its author notes that you may have to run it twice.
- the Python packages, after ViGEmBus:

```
py -m pip install -r requirements.txt esptool==5.7.0
```

vgamepad starts its own, older ViGEmBus installer if it finds none on the system. Cancel
that installer if it appears.

ViGEmBus is no longer maintained by its author. It works, but will not receive security
fixes. `--test` runs without it.

## Setup

### 1. Flash the firmware

This replaces the firmware on the board. It does not reliably erase everything else that
was stored there.

```
py -m esptool --chip esp32c6 write_flash 0x0 bin/esp_on_fire.bin
```

If you prefer not to trust a ready-made file, see
[Verifying the ready-made firmware](docs/development.md#verifying-the-ready-made-firmware)
or build it yourself.

If the board is not found: hold the BOOT button, plug in USB, release the button
and repeat the command. Afterwards unplug the board once and plug it in again.

### 2. Pair the controller

```
py esp_on_fire.py --test --pair
```

You can also do this without a terminal: start `start.bat` and answer the question with
Yes, or later right-click the icon and choose *Pair controller*. The terminal shows more detail.

Wait for "Pairing is open", then hold the Home button on the controller for about
10 seconds. It worked if "Pairing successful" and "Setup complete" appear and
LED 1 on the controller lights up briefly. The pairing window closes after 2 minutes or after the
first attempt. It opens only once per start; run the command again if you missed it.

The first start with `--pair` creates `network.txt` with three lines: network name, random
passphrase and receiver address. **The controller remembers all three.** So:

- Keep the file. Without it you have to pair again.
- Do not publish it. `.gitignore` excludes it.
- Copy it along when you switch to another PC or board, then no new pairing is
  needed.
- Never run two receivers with the same file at the same time.

See [Network credentials](docs/network-credentials.md) for taking over an existing pairing.

### 3. Check the input

```
py esp_on_fire.py --test
```

Press Home **briefly**. After "Setup complete" every change is printed, for
example `L(0, 0) R(0, 0) LT=0 RT=255 A`.

## Usage

Double-click `start.bat`, or run `create_shortcut.bat` once to get a desktop
shortcut with the logo. Then press Home briefly. If the controller falls asleep, a short
press on Home wakes it up and the program reconnects.

### Icon next to the clock

Windows may hide the icon behind the small arrow; drag it out to keep it visible.

| Color | Meaning |
|---|---|
| grey | no board found, or not paired yet |
| orange | board ready, waiting for the controller |
| green | controller connected |

A left click opens the controller window, a right click the menu:

| Entry | Effect |
|---|---|
| Show controller | the window: pressed buttons light up, sticks and triggers move |
| Pair controller | opens pairing for up to 2 minutes, then hold Home for about 10 seconds |
| Start with Windows | starts the program when you sign in, with the options it was started with |
| Open log | shows `esp_on_fire.log` |
| Quit | ends the program; closing the window only hides it |

The Xbox pad exists only while the controller is connected and for one minute after that, so
games do not see a pad nobody is using. The skin is chosen at the top right of the window, see
[Skins](docs/skins.md).

### In a terminal

```
py esp_on_fire.py
```

This works as before, without icon and window. The Xbox pad exists as long as the program runs.
Quit with Ctrl+C. `joy.cpl` (`Win+R`) shows whether Windows sees the pad.

| Option | Effect |
|---|---|
| `--tray` | icon next to the clock and controller window; `start.bat` without options does this |
| `--demo` | the controller window with simulated input, needs no hardware |
| `--test` | print the input, do not create an Xbox pad |
| `--pair` | pair the controller |
| `--port COMx` | use this serial port; required if several ESP32 boards are connected |
| `--channel 1-11` | Wi-Fi channel, default 6 |
| `--internal-antenna` | use the built-in instead of the external antenna (XIAO ESP32-C6 only) |
| `--ignore-wake-press` | do not pass the Home press that wakes the controller to Windows |
| `--duration S` | stop after S seconds |
| `--version` | show the version and quit |

## Button mapping

| Controller | Xbox pad |
|---|---|
| A, B, X, Y | A, B, X, Y |
| shoulder buttons | LB, RB |
| triggers | LT, RT (analog, 0 to 255) |
| sticks, stick clicks | sticks, L3, R3 |
| D-pad | D-pad, including diagonals |
| Home | Guide |
| Back | Back |
| Menu | Start |

The controller also reports volume, search and playback buttons. They are
currently not passed on.

## Status and limitations

This is an early version (0.x). It works, but options and files may still change between
versions. See the [changelog](CHANGELOG.md).

| Item | Status |
|---|---|
| pairing, reconnecting, input, Xbox pad | working on real hardware |
| icon, menu, window, skins, pairing from the menu, start with Windows | working on real hardware |
| `--ignore-wake-press`, recovery after unplugging the board | tested with a simulated controller only |
| latency, range | not measured |
| vibration | not available, the controller does not report a motor |
| headphone jack | not supported |
| more than one controller | not supported |

## Files

```
bin/esp_on_fire.bin     ready-made firmware, complete image for address 0x0
bin/THIRD-PARTY-NOTICES.txt  licenses of the third-party code in the image
firmware/               firmware source (ESP-IDF 5.5.7)
esp_on_fire.py          Windows program: protocol and Xbox pad
tray.py                 icon next to the clock and controller window
skins/                  looks of the controller window
start.bat               start by double-click; with options it runs in a terminal
create_shortcut.bat     puts a shortcut with the logo on the desktop
assets/                 logo, diagram, Windows icon, social preview image
requirements.txt        Python packages
docs/                   documentation
tests/                  tests without hardware
tools/cut_skin.py       makes a skin from two pictures
SECURITY.md             how to report a vulnerability, known limits
CHANGELOG.md            what changed in each version
network.txt             created when pairing, never commit it
settings.json           the chosen skin
esp_on_fire.log         log of the last run, never commit it
```

## AI disclosure

This project was made with the help of AI:

- **Code, firmware, documentation and the architecture diagram** were made with
  [Claude](https://claude.ai) by Anthropic, directed by a human who also tested
  on the real controller and board.
- **The logo and the artwork of the skins** (except Neutral) were created with [ChatGPT](https://chatgpt.com) by
  OpenAI. The Windows icon, the social preview image and the single parts of the skins were
  derived from them with Claude.

What has been tested on real hardware and what has not is listed under
[Status and limitations](#status-and-limitations).

## License and credits

- `esp_on_fire.py` and everything not listed below: **GPL-2.0-only**, see
  [LICENSE](LICENSE). Session flow and packet formats follow the former Linux
  driver `ozwpan` and `ozproto` from
  [satyrnidae/shieldd](https://github.com/satyrnidae/shieldd).
- `firmware/`: **MIT**, see [firmware/LICENSE](firmware/LICENSE). The firmware only
  forwards packets and contains no code from these projects.
- `bin/esp_on_fire.bin` is built from `firmware/` and also contains compiled code from
  [ESP-IDF](https://github.com/espressif/esp-idf) and other projects. Their license
  texts are in [bin/THIRD-PARTY-NOTICES.txt](bin/THIRD-PARTY-NOTICES.txt). Keep this file
  together with the image when you pass it on.
- vgamepad (MIT), pyserial (BSD) and ViGEmBus are not included here; you install
  them separately.

This is an independent project for using hardware you own. It is not affiliated
with or endorsed by Amazon, Atmel, Microsoft, Seeed Studio, Espressif, Valve, Anthropic
or OpenAI.
All names are trademarks of their owners.
