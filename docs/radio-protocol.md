# Radio protocol

[Back to the overview](../README.md)

This page describes what the project uses and what was observed on a real
controller. It is not a complete specification. Multi-byte values are little
endian.

## Radio and pairing

- radio chip: Ozmo OZ2000 (later Atmel), 2.4 GHz only
- roles: the PC or ESP32-C6 is the access point, the controller is a normal client
- encryption: WPA2-PSK with AES (CCMP)
- pairing: WPS push button, triggered by holding Home

### How the controller recognises its network

Experiments with a Linux access point showed:

| Changed | Still connects? |
|---|---|
| Wi-Fi channel | yes |
| Wi-Fi Direct information in the beacon | yes |
| address of the access point (BSSID) | **no** |

So network name, passphrase **and** address have to stay the same. In turn,
another device with the same three values can take over without pairing again. This is
what `network.txt` is for.

## Packet layout

After the Ethernet header (destination, source, Ethertype `0x892E`):

| Byte | Meaning |
|---|---|
| 0 | control byte |
| 1 | low byte of the last received packet number |
| 2 to 5 | own packet number |
| from 6 | elements: type (1 byte), length (1 byte), content |

An element of type 0 ends the list; trailing zeros are padding.

| Control bit | Meaning |
|---|---|
| `0x04` | protocol version (mask `0x0C`) |
| `0x10` | byte 1 acknowledges a packet |
| `0x20` | isochronous packet (audio) |
| `0x40` | more packets follow |
| `0x80` | acknowledgement requested |

### Triggers

The PC never sends on its own. About 60 times per second the controller sends a
packet with `0x80`, the *trigger*, even if it has nothing to say. The PC replies at
once and attaches waiting data. It repeats unacknowledged packets on the next
trigger. Without replies the controller gives up the session.

### Elements

| Type | Name | Direction |
|---|---|---|
| `0x06` | connect request | controller to PC |
| `0x07` | connect response | PC to controller |
| `0x08` | disconnect | controller to PC |
| `0x11` | parameter update | ignored |
| `0x12` | farewell before sleeping | ignored, only carried neutral states |
| `0x31` | application data | both |

**Connect request** (at least 29 bytes): byte 0 mode, byte 18 previous session
number, bytes 23 and 24 requested services, byte 25 maximum packet length divided
by 16.

**Connect response** (12 bytes): mode, status (0 = ok), 3 padding bytes, session
number, services (2 bytes), 4 padding bytes.

## USB inside application data

The content of `0x31` is: application (1 = USB), sequence number, type, request
number, data. The sequence starts at 0, then runs from 1 to 255 and skips 0 when it
wraps around.

| Type | Meaning |
|---|---|
| 1 / 2 | request descriptor / response |
| 3 / 4 | set configuration / response |
| 5 / 6 | set interface / response |
| 7 / 8 | class or vendor request / response |
| 23 | endpoint data, here the input |

For type 23 the request number is replaced by: endpoint, format (1 = several units
of equal length), unit length, data.

## Setup

`Host.steps()` lists what happens after every new session:

1. device descriptor (18 bytes), returns `1949:0406`
2. configuration (222 bytes, read as 200 and 22)
3. activate configuration 1
4. SET_IDLE
5. report descriptor (212 bytes, read as 200 and 12)
6. **GET_REPORT for reports 1 and 2**
7. headphones and microphone off (interfaces 2 and 3 to setting 0)
8. LED 1 on

> **Important:** step 6 is not optional. Without these two requests not a single
> input arrived, although everything else worked.

If the controller still sends nothing 12 seconds after setup, the program starts
polling the button state.

## Input reports

### Report 1: gamepad (11 bytes)

| Byte | Content |
|---|---|
| 0 | `01` |
| 1, 2 | left stick X, Y (signed, -127 to 127; up is negative) |
| 3, 4 | right stick X, Y (same) |
| 5 | right trigger (0 to 255) |
| 6 | left trigger (0 to 255) |
| 7, 8 | buttons, see below |
| 9 | low 4 bits: D-pad, 0 = neutral, 1 = up, then clockwise up to 8 |
| 10 | battery level |

| Bit | Button | Bit | Button |
|---|---|---|---|
| 0 | A | 10 | Back |
| 1 | B | 11 | Start |
| 3 | X | 12 | Guide |
| 4 | Y | 13 | L3 |
| 6 | LB | 14 | R3 |
| 7 | RB | | |

Example: `01 00 81 00 00 00 ff 01 00 00 c8` means left stick fully up, left trigger
fully pressed, A pressed.

### Report 2: media buttons (3 bytes)

Byte 0 is `02`. Byte 1 from bit 0 on, continuing in byte 2: Home, Back, Menu, Search,
Mute, Volume down, Volume up, Play/Pause, Subtitles. The program uses the first three.

### Output

Output report 1 (`01` and one byte) controls the LEDs with four bits. Bit 0 is LED 1.
The controller does not report a vibration motor.
