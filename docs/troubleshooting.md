# Troubleshooting

[Back to the overview](../README.md)

Always test with printed input first:

```
py esp_on_fire.py --test
```

## Board and firmware

| Message or symptom | Cause and fix |
|---|---|
| esptool does not find the board | Hold BOOT, plug in USB, release, try again. Try another cable, many have no data lines. |
| `No usable ESP32-C6` | Check cable and port. If necessary, specify the port shown in the Device Manager: `--port COMx`. |
| `Found several ESP32 boards` | Choose the right one with `--port COMx`. |
| `no answer. Is the ESP on Fire firmware flashed?` | The firmware is missing, or the port belongs to another ESP board. Unplug the board once after flashing. |
| `The firmware on the board is outdated` | It still works, but fixes are missing. Flash `bin/esp_on_fire.bin` again; your pairing stays valid. |
| `unsupported firmware` | The firmware and `esp_on_fire.py` are from different versions. Flash `bin/esp_on_fire.bin` again. |
| `Access is denied` or `PermissionError` | Another program uses the port, such as a serial monitor or a second instance. |
| `pyserial is missing`, `vgamepad is missing` | `py -m pip install -r requirements.txt` |
| `Could not create the virtual pad`, `The virtual pad stopped working` | Install ViGEmBus 1.22.0 and restart Windows. |

## Icon and window

| Message or symptom | Cause and fix |
|---|---|
| no icon visible | It may be behind the small arrow next to the clock. Drag it to the taskbar. |
| `ESP on Fire is already running` | Only one instance with an icon can run. Use the existing icon. |
| `Python was installed without Tk` | Run the Python installer again, choose Modify and add "tcl/tk and IDLE". |
| buttons light up, but games see no pad | See `No Xbox pad` in the window or log. Install ViGEmBus 1.22.0 and restart Windows. |
| an old version starts with Windows | In the menu of the new version, choose *Start with Windows*. It replaces the old entry. |
| after changing options, Windows starts with the old ones | Switch *Start with Windows* on again; it saves the options of the running program. |
| `Cannot load the skin` | A picture is missing or broken, see [Skins](skins.md). |

## Controller

The four LEDs on the controller:

| LEDs | Meaning |
|---|---|
| running light, 1-2-3-4 | not connected, searching for its network or pairing |
| LED 1 lights up briefly | connected and set up |
| all off | connected or asleep; the LEDs do not tell the difference |

To see whether the controller is asleep, look at the program: it prints
`Controller is asleep or disconnected` after about 4 seconds of silence.

| Message or symptom | Cause and fix |
|---|---|
| `Waiting for the controller` does not go away, LED on the board is off | The controller is not on the network. Press Home **briefly** and check the batteries. If that does not help, pair again. |
| LED on the board is on, but no input | Look at `esp_on_fire.log`: lines with `<` come from the controller, lines with `>` from the PC. |
| the controller was used with a Fire TV device | It has probably stored another network. Pair again with `--pair`. |
| `There is no network.txt` | Copy the file from the folder you used before, for example after unpacking a new version. If it is lost, pair again with `--pair`. |
| network is up, but the controller never joins | `network.txt` may be from an earlier pairing. Only the file from the latest pairing works. Compare the `address` in the output with the third line of your other copies. |
| `Pairing timed out` | Run the command again and hold Home for about 10 seconds, close to the board. |
| `two devices tried to pair at the same time` | Another device nearby is using WPS. Wait a moment and try again. |
| it connects only sometimes | Two receivers may be using the same `network.txt`. Switch one off. |
| `Setup finished, but not everything worked` | The controller did not answer some requests. If input arrives anyway, ignore it. Otherwise press Home again or restart the program. |
| `Controller is asleep or disconnected` | Normal after a longer break. Press Home briefly. |

## Radio

For dropouts or noticeable delay:

1. Change the channel: `--channel 1` or `--channel 11`.
2. Check the antenna connector. On the XIAO ESP32-C6, compare with
   `--internal-antenna`.
3. Use an extension cable to move the board away from USB 3 ports and metal;
   USB 3 can disturb 2.4 GHz.

## Windows, Luna and Steam

- `joy.cpl` shows whether an Xbox 360 controller is present and reacts.
- If Luna does not find the pad, reload the page and press a button.
- If a game reacts twice, a second pad or mapping tool is probably running.

### The Home button opens Steam

This is expected: Home arrives as the Guide button of an Xbox pad. One press brings
Steam to the front, two open Big Picture mode. The press that wakes the
controller counts as well.

To suppress only the **wake-up press**, start with

```
py esp_on_fire.py --tray --ignore-wake-press
```

and choose *Start with Windows* in the menu to keep the option.

Home is then ignored during the first 3 seconds of every new connection, and a press
that began in that time until it is released. After that it works normally.

To stop Steam from reacting to Home **at all**, change it in Steam under *Settings >
Controller*: turn off "Guide button focuses Steam" and restart Steam. Users report
that this is not always enough. In that case use *Test Device Inputs* to set up
the inputs again and skip the Home button.

## Reporting a problem

`esp_on_fire.log` is overwritten on every start, so copy it first. Packet contents are
recorded for the first few minutes only, messages throughout. It contains
packets and hardware addresses, but not the Wi-Fi passphrase. Remove the addresses
before posting it, and never post `network.txt`. The first line of the log shows the
version; please mention it, or run `py esp_on_fire.py --version`.
