# Network credentials: what goes into `network.txt`

[Back to the overview](../README.md)

**In short:** you normally do not have to look anything up. If the file is missing,
`py esp_on_fire.py --test --pair` creates it with new random values, and the
controller adopts them during pairing. Without `--pair` no file is created. You only need
to fill it in by hand if the controller is already paired with another access point of
yours and should move without pairing again.

## Format

Three lines of plain text, in the same folder as `esp_on_fire.py`:

```
DIRECT-FC-Example
examplepassphrase
02:12:34:56:78:9a
```

| Line | Content | Rules |
|---|---|---|
| 1 | network name (SSID) | 1 to 32 ASCII characters, no spaces |
| 2 | passphrase (WPA2) | 8 to 63 ASCII characters, no spaces |
| 3 | receiver address (BSSID) | 6 hex pairs separated by colons |

Line 3 is the address of the **receiver** the controller is paired with, **not**
that of the controller and not the factory address of the ESP32-C6. The board
adopts the address given here.

The channel is not part of the file. The controller does not care about it; choose
it with `--channel`.

## Which case applies?

| Situation | What to do |
|---|---|
| starting from scratch | [A: let the program create it](#a-let-the-program-create-it) |
| already paired with an ESP32-C6, new PC or new board | [B: copy the file](#b-copy-the-file) |
| paired with a Linux access point | [C: take it from the Linux machine](#c-take-it-from-the-linux-machine) |
| paired with a Fire TV device | [D: pair again](#d-fire-tv-device-pair-again) |
| you want your own values | [E: choose them yourself](#e-choose-them-yourself) |

### A: Let the program create it

```
py esp_on_fire.py --test --pair
```

This writes the network name `DIRECT-FC-Gamepad`, a random passphrase and a random
address. Then hold Home for about 10 seconds.

### B: Copy the file

Copy `network.txt` to the new PC. The same goes for a new board: the values are
stored in this file only, not in the ESP32-C6.

### C: Take it from the Linux machine

Network name and passphrase are in the `hostapd` configuration (the path may differ):

```
sudo grep -E '^(interface|ssid|wpa_passphrase)=' /etc/hostapd/hostapd.conf
```

Get the address **while the access point is running**:

```
iw dev
```

Look for the entry with `type AP` and take its `addr` line. The `ssid` is shown there,
too. If the access point is not running, the following works as well, provided
that `hostapd` does not set another address with `bssid=`. Replace `wlan0` with
your interface:

```
cat /sys/class/net/wlan0/address
```

### D: Fire TV device: pair again

Name and address of the Fire TV network may be visible over the air, but the
passphrase is not. It is stored in an area that ADB cannot read without root. Use
A instead. The controller then belongs to the ESP32-C6; to use it with the Fire TV
device again, pair it there again.

### E: Choose them yourself

- **Network name:** names starting with `DIRECT-FC-` are known to work. Stick to
  that pattern when in doubt.
- **Passphrase**, random:
  ```
  py -c "import secrets,string; print(''.join(secrets.choice(string.ascii_letters+string.digits) for _ in range(16)))"
  ```
- **Address**, random and marked as locally administered:
  ```
  py -c "import secrets; print('02:' + secrets.token_bytes(5).hex(':'))"
  ```
  Starting with `02`, it cannot clash with a factory address. The first
  hex pair must be even, otherwise it is not a valid device address.

Pair again after changing any of the three lines.

### Renewing an older file

Version 0.1.0 created passphrases with 12 characters (48 bits). They keep working. Newer
versions create 16 characters (about 95 bits). To switch, rename `network.txt`, run
`py esp_on_fire.py --test --pair` and pair again.

## Checking the address

Any Windows PC with Wi-Fi shows what is really on the air:

```
netsh wlan show networks mode=bssid
```

The `BSSID` listed for your network name must match line 3. Recent Windows versions
require location services to be enabled for this. The passphrase is never visible
this way.

## If it does not work

| Symptom | Cause |
|---|---|
| `network.txt is invalid` | missing line, short passphrase, space, non-ASCII character or a typo in the address |
| network is up, controller never joins | one of the three lines differs, most likely the address |
| it used to work | the old receiver is still running, or the controller was paired elsewhere in the meantime |

If you cannot sort it out, delete `network.txt` and start over with A.

## Keep it private

Anyone who has the file and is in radio range can join the controller network. That
gives no access to your home network. Still, do not commit the file and do not
post it in bug reports. Do not reuse the passphrase of your home Wi-Fi.
