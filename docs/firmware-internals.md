[Home](../README.md) · [Install](install.md) · [Use](using-it.md) · [Safety](safety.md)
<br>Dive deeper: [Protocol](m6ttl-protocol.md) · [Measurements](measurements.md) · [CLE](minolta-cle.md) · [Nikon](nikon-version.md) · **Firmware** · [USB](update-protocol.md) · [Build](building.md)

# How the firmware works

## Two chips

| | Main chip | Hot-shoe chip |
|---|---|---|
| Kind | STM32F4 class, Cortex-M4, 168 MHz | STM32F0 class, Cortex-M0, 16 MHz |
| Does | screen, buttons, charging, **fires the tube** | communicates with the camera, watches the X contact |
| Runs at | `0x0800C000` | `0x08002000` |
| Place in the file | `0x00000` | `0xA0000` (32 KB) |

After an update the main chip passes the hot-shoe chip its program. So installing Godox's file replaces both.

The file is plain machine code: no encryption, no signature. After `0xA8000` bytes comes a trailer: MD5 of everything before it, the file name, its length, and `AA 55 66 99 77 88 22 33`.

Between the chips:

- **PB7 → PA10** ("burn" line): low = fire, high = stop.
- **PB12 → PB6**: ready.
- A serial link for settings and status.

## Why a stock Godox fails

Two reasons, both in the hot-shoe chip:

1. **It rarely answers the M6 TTL (and sends the wrong reply to both M6 TTL and M7).** It times the camera's header pulse with a counter: 14 to 21 = "answer", 23 to 42 = "the camera sends". The M6 TTL's 100 µs pulse mostly counts **22**, which is neither, so it answers about 5 % of the time. The Leica M7's answer pulse counts **19** (inside stock's window) and its send pulse counts **35**, so stock already hears the M7—but still fails for reason 2.
2. **It says the wrong thing.** Its fixed answer `5A E0 00 1E 40 81` means digital TTL with high-speed sync. A 1998 camera doesn't open its stop line for that. And if a stop did come, the program would not look for it.

## What I changed

About 28 KB of new code, fonts and screens sits in empty flash memory. Around 30 small places in Godox's code lead to it. Every place, with its address and reason, is in [`firmware/patches/`](../firmware/patches):

```bash
python tools/patch.py Godox_iT30proL_V1.01.zip --list
```

Checksums of all files: [firmware/README.md](../firmware/README.md).

**Hot-shoe chip** ([`src/leica/shoe.s`](../src/leica/shoe.s)): wider pulse windows; recognises M6 TTL (`B4 = 0x24` → flag `0xA5`) and Leica M7 (`B4 = 0x25` Manual / `0x15` AUTO → flag `0xA7`); answers `30 60 comp 14 00 00` to both; watches CLOCK during a burst.

**Main chip** ([`src/shared/main.s`](../src/shared/main.s)): burns until the stop or the limit when the picked mode (`M6`, `M7`, or `CLE`) matches the hot-shoe chip's film flag (`0xA5`, `0xA7`, or `0xC1`); counts heat; locks until recharged; replaces stock's 1-second standby LED flash on PC11 with a smooth ~2 s gamma-corrected software-PWM breathe every 8 seconds (polling EXTI wake lines continuously for <1 µs wake latency).

**Screens** ([`src/shared/look.c`](../src/shared/look.c)): drawn over Godox's own screen, which keeps running underneath. Adds `M7` to the Leica mode cycle (`TTL > M6 > M7 > CLE > M > Multi`), persisted in the settings record spare byte (`1 = M6`, `2 = CLE`, `3 = M7`).

## One shot, step by step

1. The camera pulls X low.
2. The hot-shoe chip waits 20 µs, checks again, and pulls the burn line low.
3. The main chip waits 50 µs, checks again, and lights the tube. In total about 85 to 90 µs after X.
4. The hot-shoe chip reads CLOCK over and over. High for 2.5 µs = stop. Shorter is a spike.
5. It lets the burn line go high, and the main chip switches the tube off. About 3 µs after the camera's stop, in the emulator.
6. No stop: the main chip ends the burst after 2.99 ms (0.495 ms with the wide panel).

In M6 and M7 mode, if the stop is already there before the tube lights, the tube stays dark. In CLE mode the stop line is ignored until about 0.12 ms after X, so the tube always lights.

## Safety limits in the code

A long burst happens only when **all** of these are true. Otherwise you get Godox's own 26 µs pop.

- You picked M6, M7 or CLE on the flash.
- Wireless is off.
- The shot came through the shoe contact, not from TEST, radio or the sync socket.
- The hot-shoe chip reports the camera that belongs to the mode: an M6 TTL (`0xA5`), a Leica M7 (`0xA7`), or a silent camera (`0xC1`) for the CLE.

And after a burst:

- Its heat counts in Godox's overheat protection, always rounded up.
- "Ready" stays off for about 60 ms, so an old voltage reading can't allow a second burst.
- The hot-shoe chip ignores X for about 6 ms, so a bouncing contact can't fire twice.

Known gaps:

- The lock doesn't cover Godox's own M and Multi firing. Two triggers within about 60 ms with a mode change in between could flash twice. Hence the rule about changing modes.
- The remembered camera type never expires. Hence the rule about switching off between cameras.

## The Nikon version

The main chip's program is the same source at other addresses ([`src/nikon/nikon_map.py`](../src/nikon/nikon_map.py)). The foot is wired differently, so the hot-shoe part is written new ([`src/nikon/shoe_n.s`](../src/nikon/shoe_n.s)): it reads and answers the M6 TTL in software.

## More

The iT30Pro's screens, settings record and memory map are described well in [Rotor-Pro's FIRMWARE.md](https://github.com/Rotor-Pro/it30pro-analog/blob/main/docs/FIRMWARE.md). Not repeated here.
