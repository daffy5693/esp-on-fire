# Changelog

Versions follow [Semantic Versioning](https://semver.org). While the version starts
with 0, options and files may still change.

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
