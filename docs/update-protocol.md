[Home](../README.md) · [Install](install.md) · [Use](using-it.md) · [Safety](safety.md)
<br>Dive deeper: [Protocol](m6ttl-protocol.md) · [Measurements](measurements.md) · [CLE](minolta-cle.md) · [Nikon](nikon-version.md) · [Firmware](firmware-internals.md) · **USB** · [Build](building.md)

# How a file gets into the flash over USB

You don't need this to install: Godox's G3 does it for you. It is here for anyone who writes their own tool. `tools/flash.py` does the same.

Worked out by [Rotor-Pro/it30pro-analog](https://github.com/Rotor-Pro/it30pro-analog/blob/main/docs/UPDATE-PROTOCOL.md) from G3 and an iT30Pro F. The text below is theirs, shortened, with my results from an iT30Pro L added.

## Update mode

Switch the flash off, hold **MENU**, and plug it into the computer. The bootloader then stays, shows "Upgrade" on the screen, and
shows up on USB as

| | |
|---|---|
| Vendor / product | `0483:572B`, "Godox", "Godox_IAP" |
| Kind | HID, vendor-defined usage page `0xFF00`, no report IDs |
| Reports | 64 bytes out, 64 bytes in |

This is Godox's own documented way, and it does not need the firmware behind the bootloader: it is the way back, too.
(Device Info in the flash's settings leads to the same mode while the cable is in.)

While Godox's updater is open it holds the device, and no other program finds it (seen on macOS).

## Frames

Commands and answers are 64-byte reports of one shape:

| Offset | Size | |
|---|---|---|
| 0 | 2 | `AA 55` |
| 2 | 1 | command |
| 3 | 57 | data |
| 60 | 4 | the sum of bytes 0..59 as a 32-bit number, big-endian |

There is no key, no encryption and no CRC: every check is a plain sum of bytes.

## A transfer

| | Computer sends | Flash answers |
|---|---|---|
| Who are you | frame `A0` | frame `A1`, data = its model as text, e.g. `iT30ProF` |
| Start | one report of 64 zero bytes, then after 10 ms or more frame `00` | frame `01` |
| Erase | frame `02` | frame `03`, about 2 s later |
| Each block | frame `08`: block number (32 bit, big-endian), sum of the block's 1024 bytes (the same), then the block as 16 reports of plain data | frame `05` (iT30Pro F) or `09` (**iT30Pro L**) |

Answers `01`, `03`, `05` and `09` carry the same text every time (`Godox_iap_Device`, `V1.0.0`, `V1.0.0`): the bootloader's
name and version.

What is sent is the file from its first byte up to the trailer: for the iT30 Pro `0xA8000` bytes, 672 blocks, the main
firmware and the hot-shoe controller's firmware as one stream. The trailer (MD5, file name, end mark) never reaches
the flash. The computer checks it, and it compares the name in it with the model the flash reported; the flash itself
is never told which file it is getting.

After the last block nothing more is sent. There is no "finish" and no read-back. The flash stays in update mode
until it is unplugged and switched on.

The computer never sends an address, only block numbers from 0. `tools/flash.py` refuses a file unless the part before the trailer is exactly `0xA8000` bytes and starts like firmware for `0x0800C000`.

## Seen on the iT30Pro L

Three installs with `tools/flash.py` on Windows, all good: 672 blocks in about 19 seconds, each answered with `09`, not `05`. It names itself `iT30ProL`.

## Not known

- What a refused block looks like. No transfer has failed yet.
- What happens after an interrupted transfer. Godox's own instructions suggest that update mode survives it, but nobody has tried.
- What the iT30Pro N answers.
