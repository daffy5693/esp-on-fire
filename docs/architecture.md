# Architecture

[Back to the overview](../README.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/architecture-dark.svg">
    <img src="../assets/architecture.svg" alt="Architecture: the controller talks to the ESP32-C6 over 2.4 GHz Wi-Fi. The board forwards the packets over USB to the Windows PC, where esp_on_fire.py decodes them and ViGEmBus presents an Xbox 360 pad to games." width="100%">
  </picture>
</p>

## Who does what

| Part | Job |
|---|---|
| Controller | joins the network as a Wi-Fi client and opens the session |
| ESP32-C6 | provides the network, handles pairing, forwards packets |
| `esp_on_fire.py` | speaks the Ozmo protocol, sets up the controller, decodes input |
| `tray.py` | icon next to the clock and controller window (optional) |
| vgamepad, ViGEmBus | present an Xbox 360 pad to Windows |

## Why this split?

**The ESP32-C6 cannot act as a USB gamepad.** It only has a fixed-function USB
block for serial and JTAG, no programmable USB. The Xbox pad therefore has to be
created on the PC.

**The protocol lives in the PC program.** The firmware does not understand the
packets it forwards. Protocol bugs can be fixed in Python without flashing the
board again.

**The firmware contains no credentials.** The PC sends network name, passphrase and
address on every start, so the `.bin` is the same for everyone.

## Session flow

1. `esp_on_fire.py` looks for a serial port with the USB ID `303A:1001` and asks for
   the firmware status (`P`). It refuses firmware with another interface version. If there
   are several such ports, it uses none of them until you choose one with `--port`, because
   the credentials should not go to unknown devices.
2. If the network is off, the PC sends the network data (`C`). The ESP32-C6
   switches the antenna, sets its address and starts the network.
3. Home wakes the controller. It finds its network and joins. The LED on the
   board turns on.
4. The controller asks for a session. This is how the program recognises it.
5. The program reads the USB descriptors and sets up the device.
6. From now on the controller sends its input by itself.

## Structure of `esp_on_fire.py`

| Class | Job |
|---|---|
| `Host` | the Ozmo protocol; does no I/O, so it can be tested on its own |
| `EspLink` | connection to the ESP32-C6 over the serial port |
| `InputState` | translates HID reports into buttons and axes |
| `WakePressFilter` | implements `--ignore-wake-press` |
| `XboxPad`, `Printer` | output as a pad or as text |
| `Log` | writes `esp_on_fire.log` |
| `Control` | requests to the main loop (pair, stop) and events from it (board, controller) |

`Host.receive()` takes a packet and puts replies into `out`. The main loop `run()` passes
packets between `Host` and `EspLink`. The console and `tray.py` use the same loop.

## Structure of `tray.py`

It uses only Tk and the Windows API through `ctypes`, no further packages. Three threads:

| Thread | Job |
|---|---|
| main | the window (`App`, `ControllerView`); all Tk calls happen here |
| tray | the icon and its menu (`TrayIcon`) with a Windows message loop |
| connection | `run()` from `esp_on_fire.py` |

The connection writes the input to `Live` and directly to the Xbox pad; the window reads `Live`
about 60 times per second. A slow window therefore does not delay the pad. The other threads
leave jobs for the main thread with `App.post()`. `PadOutput` creates the pad when the
controller connects and removes it one minute after the connection is lost.

## Structure of the firmware

Everything is in `firmware/main/main.c`:

- `usb_task` parses data from the PC and calls `handle_frame`.
- `start_network` and `stop_network` control the access point.
- `open_pairing` opens WPS push button pairing.
- `on_packet` sees every received packet and forwards only `0x892E`.
- `on_event` reports joining and leaving devices to the PC as text.

### Pins

These are the pins of the Seeed Studio XIAO ESP32-C6, the board used for testing:

| GPIO | Meaning |
|---|---|
| 3 | LOW powers the antenna switch |
| 14 | HIGH selects the external, LOW the built-in antenna |
| 15 | LED on the board, on when LOW |

### Using another board

Other ESP32-C6 boards should work, but have not been tested. Keep in mind:

- The firmware always drives GPIO 3, 14 and 15 as outputs. If your board uses them for
  something else, change `RF_POWER`, `RF_SELECT` and `LED` in `main.c` and build
  the firmware again.
- Without an antenna switch on these pins, `--internal-antenna` has no effect.
- The LED may be on another pin or missing. This only affects the display.
- The USB port has to be the native one of the chip (`303A:1001`). Ports behind a
  USB-to-serial converter do not work.

## Failure handling

| Case | Reaction |
|---|---|
| program ends normally | it sends `S`, the network goes down at once |
| virtual pad fails | in a terminal the program reports it, switches the network off and ends; with the icon it reports it and keeps showing the input in the window |
| program crashes | the network goes down after about 15 s without a valid frame |
| board is unplugged or restarts | the program searches every 3 s and configures it again |
| controller is silent for 4 s | all buttons are released, the program waits for Home |
| damaged frame on USB | the checksum rejects it; the Ozmo protocol repeats unacknowledged packets |
| PC does not read fast enough | the board drops received packets instead of holding up Wi-Fi |

## Security

The network uses WPA2-PSK (AES) and leads nowhere: the board hands out no IP
addresses and forwards Ozmo packets only, in both directions. WPS is open only after
`--pair`, once per start and for at most 2 minutes. During that time another device in range
could in principle pair as well. See [SECURITY.md](../SECURITY.md) for the known limits.
