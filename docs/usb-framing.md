# USB framing between ESP32-C6 and PC

[Back to the overview](../README.md)

The ESP32-C6 shows up in Windows as a serial port (`303A:1001`). The baud rate has no
effect, data moves at USB speed.

## Frame

| Length | Content |
|---|---|
| 2 | `A5 5A` |
| 1 | type, an ASCII letter |
| 2 | payload length, little endian, at most 1600 |
| n | payload |
| 2 | checksum of type, length and payload |

The checksum is Fletcher-16 (modulo 255, starting at 0): first sum `a`, then sum
`b`. It detects transmission errors, not manipulation, and cannot tell `00` from `FF`.
The receiver skips anything before a frame, such as boot messages.

Example, a `P` frame without payload: `A5 5A 50 00 00 50 F0`

## PC to ESP32-C6

| Type | Meaning | Payload |
|---|---|---|
| `P` | ping, ask for the status | empty |
| `C` | start the network | see below |
| `W` | open pairing (WPS), only while the network is up | empty |
| `T` | transmit an Ethernet frame | complete frame starting with the destination address, Ethertype `0x892E` only |
| `S` | stop the network | empty |
| `V` | ask for the firmware version | empty |

Payload of `C`:

| Length | Field |
|---|---|
| 1 | antenna: 1 = external, 0 = built-in |
| 1 | Wi-Fi channel, 1 to 11 |
| 6 | address of the access point |
| 1 + n | length and network name (1 to 32 characters) |
| 1 + m | length and passphrase (8 to 63 characters) |

## ESP32-C6 to PC

| Type | Meaning | Payload |
|---|---|---|
| `P` | status, reply to `P` and after the network started | `esp_on_fire 2 on` or `esp_on_fire 2 off` |
| `V` | firmware version, reply to `V` (since 0.1.1) | text, for example `0.1.1` |
| `R` | received Ethernet frame | Ethertype `0x892E` only |
| `L` | message | text, shown by the program with `[ESP]` |

The number in the status is the version of this USB interface, not that of the
firmware, which `V` returns. It only changes when the frames change and the firmware has to be flashed again.

## Timing

- The PC sends `P` every 3 seconds, every 0.5 seconds while connecting.
- If it hears nothing for 10 seconds, the connection counts as lost.
- If the ESP32-C6 receives no valid frame for about 15 seconds, it switches the network off.
- If the status is "off", the PC sends the network data again.
