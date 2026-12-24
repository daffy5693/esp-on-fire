# Security

## Reporting a vulnerability

Please do not open a public issue. Use **Security > Report a vulnerability** on the GitHub
page of this repository. Do not include your `network.txt`.

This is a hobby project, so there is no guaranteed response time. Only the latest version
receives fixes.

## Known limits

- **Pairing:** WPS push button lets any device in range join while the window is open, for at
  most 2 minutes after `--pair`.
- **Radio:** Jamming or forced disconnects interrupt the connection.
- **Controller network:** Anyone who knows the passphrase can fake gamepad input. The network
  has no connection to your home network or the internet.
- **Board:** Secure boot and flash encryption are not enabled by this firmware. Anyone holding
  the board can read or replace the firmware. The credentials are only kept in its memory
  while it is running.
- **USB:** The program cannot verify that a board is genuine. Only connect boards you trust.
- **PC:** Programs running under your account can read `network.txt`.
- **ViGEmBus:** The driver for the virtual pad is no longer maintained by its author.
