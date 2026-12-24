# Changelog

Versions follow [Semantic Versioning](https://semver.org). While the version starts
with 0, options and files may still change.

## 0.2.0

Icon next to the clock and a window that shows the controller. The firmware is unchanged,
**no flashing needed**; copy your `network.txt` to the new folder.

- `start.bat` without options now runs in the background with an icon that shows the state.
  Its menu offers pairing, starting with Windows, the log and quitting
- Controller window: pressed buttons light up, sticks and triggers move
- Skins: Neutral (default), Cyberpunk Neon, Steampunk Gold, Mystery Dark, or [your own](docs/skins.md)
- With the icon, the Xbox pad only exists while the controller is connected
- New options `--tray` and `--demo`. The terminal version and its options work as before
- Tests on Windows for every change

## 0.1.1

Security and robustness, after a review of version 0.1.0. No serious vulnerability was found.
**Flash the firmware again** to get all fixes; an existing `network.txt` and pairing stay valid.

Program:

- The credentials go to one board only. With several ESP32 boards, choose one with `--port`
- `--pair` opens pairing once per start, even if the board restarts
- New passphrases are stronger (16 characters)
- `network.txt` is only created with `--pair`, not by accident in a new folder
- If the virtual pad fails, the network is switched off and the program ends cleanly
- Clear messages instead of crashes for problems with files, ports and output
- "Setup complete" only appears if every step worked
- Shows the firmware version and says when the board needs an update
- Text from the board is shown without control characters
- `network.txt` and the log are always next to the program; the log keeps later messages
- Old data from an interrupted run is ignored when connecting
- Limits for waiting packets; a disconnect ends the session

Firmware:

- Built with ESP-IDF 5.5.7 instead of 5.5.1, with stack protection
- WPS is switched off when the pairing window closes unused
- Only forwards controller packets in both directions, checks channel and address
- Reports its version
- A slow PC no longer holds up the Wi-Fi task
- Storage is erased only for the two errors that require it

Installation:

- ViGEmBus 1.22.0 recommended, because older installers contain an outdated updater
- Fixed versions of the Python packages; safer batch files

## 0.1.0

First version.

- Firmware for the ESP32-C6: provides the network, pairs by WPS, forwards packets over USB
- Windows program: sets up the controller and presents an Xbox 360 pad
- Optional: ignore the Home press that wakes the controller (`--ignore-wake-press`)
- Desktop shortcut and documentation
