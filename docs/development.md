# Development

[Back to the overview](../README.md)

## Building the firmware

Built with [ESP-IDF](https://github.com/espressif/esp-idf) **v5.5.7**. Replace
`PORT` with the serial port of the board.

```
cd firmware
idf.py set-target esp32c6
idf.py build
idf.py -p PORT flash
```

To create a single file like `bin/esp_on_fire.bin`, which ends up in `firmware/build`:

```
idf.py merge-bin -o esp_on_fire_full.bin
```

You can flash your own build instead of the ready-made file:

```
py -m esptool --chip esp32c6 write_flash 0x0 firmware/build/esp_on_fire_full.bin
```

## Verifying the ready-made firmware

You do not have to trust `bin/esp_on_fire.bin`. The build is reproducible: the same source
code and the same ESP-IDF version give exactly the same file.

**Look at the automatic check.** GitHub rebuilds the firmware for every change and compares
it with the file in the repository. The results are public under
[Actions > Verify firmware](https://github.com/daffy5693/esp-on-fire/actions/workflows/firmware.yml).

**Or check it yourself.** With [Docker](https://www.docker.com) you do not need to install
ESP-IDF. In the project folder (Linux, macOS or PowerShell):

```
docker run --rm -v "${PWD}:/project" -w /project/firmware espressif/idf:v5.5.7 bash -c "idf.py set-target esp32c6 && idf.py build && idf.py merge-bin -o verify.bin"
```

Then compare the two files. On Windows (PowerShell), both hashes must be the same:

```
Get-FileHash bin/esp_on_fire.bin, firmware/build/verify.bin
```

On Linux or macOS, no output means they are identical:

```
cmp bin/esp_on_fire.bin firmware/build/verify.bin
```

If they differ, check the ESP-IDF version first and that you use the source code of the same
release. The comparison covers this project's code and ESP-IDF. The Wi-Fi libraries that are
part of ESP-IDF are supplied by Espressif in compiled form only.

### Important settings in `sdkconfig.defaults`

| Setting | Reason |
|---|---|
| `ESP_WIFI_WPS_SOFTAP_REGISTRAR` | WPS pairing as an access point |
| `ESP_CONSOLE_NONE` | console output would disturb the USB frames |
| `ESP_SYSTEM_PANIC_SILENT_REBOOT` | restart silently after a crash, the PC configures the board again |
| `COMPILER_STACK_CHECK_MODE_STRONG` | stops the firmware if a function overwrites its stack |
| `ESP_WIFI_ENTERPRISE_SUPPORT=n` | leaves out unused code |
| `APP_REPRODUCIBLE_BUILD` | keeps build paths and dates out of the binary |

### Newer ESP-IDF versions

The firmware uses internal functions from `esp_private/wifi.h`:
`esp_wifi_internal_reg_rxcb`, `esp_wifi_internal_tx` and
`esp_wifi_internal_free_rx_buffer`. They make it possible to exchange packets with a
custom Ethertype without an IP stack, but they are not a stable API and may
change.

## Changes that need no flashing

Protocol, button mapping and output are in `esp_on_fire.py`:

- icon, window and skins: `tray.py`, `skins/`
- buttons: `BUTTONS`, `MEDIA` and `DPAD`
- mapping to the Xbox pad: `XboxPad.codes`
- setup: `Host.steps()`
- wake-up press: `WakePressFilter.SECONDS`

If you change the USB frames, adapt both sides and increase the version in `INTERFACE`
(`main.c`) and `FIRMWARE` (`esp_on_fire.py`).

## Tests

```
py -m unittest discover tests
```

These need no hardware. On GitHub, the "Windows" check runs them with the oldest and newest
supported Python. It also opens the real icon, menu and window with simulated input
(`tests/windows_ui.py`) and keeps screenshots as an artifact of the run. Radio, board and Xbox
pad are not part of these checks and have to be tested by hand.

## Drawing the skins

`tools/make_skins.py` draws the supplied skins as HTML and SVG and saves them
as PNG. It needs `pillow`, `numpy`, `scipy`, `playwright` with Chromium and three free fonts (SIL Open Font
License) from npm; the fonts themselves are not part of this repository:

```
npm install @fontsource/orbitron @fontsource/cinzel @fontsource/bodoni-moda
python tools/make_skins.py node_modules/@fontsource
```

## Releasing a version

1. Update `__version__` in `esp_on_fire.py` and add an entry to `CHANGELOG.md`.
2. If the firmware changed, set `PROJECT_VER` in `firmware/CMakeLists.txt` and
   `FIRMWARE_VERSION` in `esp_on_fire.py` to the new version. Rebuild
   `bin/esp_on_fire.bin` and say in the changelog that it has to be flashed again. The
   "Verify firmware" check must pass. Update `bin/THIRD-PARTY-NOTICES.txt` if
   the ESP-IDF version changed. Check the
   [ESP-IDF advisories](https://github.com/espressif/esp-idf/security/advisories).
3. The "Windows" check must pass. Test with a real controller, then merge.
4. Create a GitHub release with the tag `vX.Y.Z`.

## Lessons learned

| Approach | Result |
|---|---|
| Linux access point with the protocol in Python | works; this is how the protocol was worked out |
| Windows mobile hotspot | the controller never connected on the one adapter tried |
| Wi-Fi Direct through the Windows API | the group started, but no request ever arrived on the one adapter tried |
| **ESP32-C6 as access point on the USB port** | works, this project |

- Without GET_REPORT during setup the controller sends no input, see
  [Radio protocol](radio-protocol.md#setup).
- Some Linux Wi-Fi drivers drop the very short EAPOL-Start packet the controller sends.
  Pairing then hangs without an error message.

## Open items

- [ ] measure latency and range
- [ ] show the battery level
- [ ] pass on the media buttons
- [ ] variant for the ESP32-S3: it has programmable USB and could act as a gamepad
      itself, without any program on the PC
