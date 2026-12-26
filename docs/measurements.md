[Home](../README.md) · [Install](install.md) · [Use](using-it.md) · [Safety](safety.md)
<br>Dive deeper: [Protocol](m6ttl-protocol.md) · **Measurements** · [CLE](minolta-cle.md) · [Nikon](nikon-version.md) · [Firmware](firmware-internals.md) · [USB](update-protocol.md) · [Build](building.md)

# Measurements

One Leica M6 TTL, one Minolta CLE and one Godox iT30Pro L, December 2026. The recordings are in [`captures/`](../captures), so you can check every number here.

```bash
pip install numpy
python tools/stops.py captures/m6ttl-first-stops.npz        # when the camera said stop, shot by shot
python tools/decode.py captures/m6ttl-first-stops.npz       # every message between camera and flash
python tools/lightburst.py captures/m6ttl-light-1.wave      # how long one burst was
```

## 1. The M6 TTL sends a stop

`m6ttl-first-stops.npz`, 22 December. A small computer answered the camera. The Godox only gave light, at full power, against a wall at 1.5 m. Dim room, film loaded, 1/30.

| Shot | Answer to the camera | Setting | Stop after X |
|---|---|---|---|
| 1 | `30 60 00 14 00 00` | ISO 400, f/4 | 0.129 ms |
| 2 | the same | the same | 0.130 ms |
| 3 | `5A E0 00 1E 40 81` (stock Godox) | ISO 400, f/4 | none |
| 4 | `30 60 00 14 00 00` | ISO 400, f/8 | 0.155 ms |
| 5 | the same | ISO 400, f/16 | 0.245 ms |
| 6 | the same | ISO 100, f/16 | 1.215 ms |
| 7 | the same | ISO 400, f/4, lens cap on | none |

Each step from f/4 to f/8 to f/16, and from ISO 400 to 100, needs four times the light. The stop comes later each time, repeats to 1 µs, and never comes with the cap on. So it is the light on the film that causes it.

## 2. The answer's mode decides

`m6ttl-torch-modes.npz`, 22 December. A torch into the lens, no shots. With mode 3 (`30 60 00 14 00 00`), or with all zeros, CLOCK shows the light for a long time after waking. With mode 4 (`40 60 00 14 00 00`) or the stock Godox answer it does not. Between mode 3 and mode 4 only the first byte differs.

## 3. The camera obeys compensation

`m6ttl-compensation.npz`, 23 December. ISO 400, f/16. Set up as in 1: a small computer answered, the Godox only gave light. The distance was not noted, so compare the times with each other, not with 1.

| Byte 3 | Means | Stop after X |
|---|---|---|
| `2C` | −2 stops | 0.140 ms |
| `26` | −1 | 0.149, 0.149 ms |
| `00` | 0 | 0.167, 0.167, 0.168 ms |
| `06` | +1 | 0.202 ms |
| `0C` | +2 | 0.272 ms |

Counted from 0.131 ms (a fitted starting point, not a measured one), the time nearly doubles per stop: 0.98 stop measured per stop asked for.

These recordings cover −2 to +2. The flash goes from −3 to +3, on the same scale (`32` to `12`). The −3 end is shown on film in [section 7](#7-on-film). I have no recording of the signal at ±3.

## 4. A stock Godox rarely answers at all

| Recording | Firmware | Answered |
|---|---|---|
| `godox-stock-replies.npz` | Godox V1.01 | 8 of 163 questions |
| (not included) | my first patch | 143 of 143 |

The camera's 100 µs question lands in a gap between two time windows in the Godox. [More](firmware-internals.md#why-a-stock-godox-fails).

`godox-patched-replies.npz` shows the later M6 mode answering `30 60 00 14 00 00`, and `1A E0 …` in M. In that recording the loose test adapter lost 11 of 108 messages.

## 5. The M6 TTL cuts the real flash

`m6ttl-light-1` to `-7.wave`, 23 December. The Godox sat straight on the camera. A red LED used as a light sensor measured the burst. Wall at about 1.5 m, 1/30, ISO 400 unless noted.

![Bursts on the M6 TTL](img/m6ttl-bursts.png)

| Shot | Setting | Burst |
|---|---|---|
| 1 | M mode, 1/8 | 96 µs |
| 2, 3 | f/4 | 72 and 44 µs |
| 4 | f/8 | 48 µs |
| 5 | f/16 | 104 µs |
| 6 | f/16, ISO 100 | 164 µs |
| 7 | lens cap on | 2.0 ms, fades by itself: full flash |

Limits:

- Why the two f/4 shots differ is not known.
- f/4 and f/8 are near the shortest burst the flash can give, so f/4 at this distance probably comes out too bright.
- The LED was at its limit near the peak. The times are good; the brightness is not.

This was the build before the current one. The current build has the same firing code for the M6. It was then checked on the M6 TTL by eye (f/4, f/16, cap on), not measured.

## 6. The CLE cuts the real flash

`cle-light-1` to `-7.wave`, 25 December, with the current build. Dial at A, wide panel in place. Times are for light above 30 % of its peak. The labels in the picture use a lower limit, so they are longer.

![Bursts on the CLE](img/cle-bursts.png)

| Shot | Setting | Burst |
|---|---|---|
| 1 | TEST button | 24 µs |
| 2, 3 | f/4 | 32 and 24 µs |
| 4 | f/8 | 40 µs |
| 5 | f/16 | 60 µs |
| 6 | f/16, ISO 100 | 100 µs |
| 7 | lens cap on | 468 µs: my limit with the wide panel |

With the dial at the manual 1/60 (`cle-dial60-light-*.wave`), four shots from f/4 to cap on all gave the same full burst of 556 to 568 µs. The shots at A before and after them were cut at 40 and 36 µs. The wide panel was out for this test, so the 0.495 ms limit did not apply.

![The CLE at A and at 60](img/cle-dial-60.png)

## 7. On film

On the M6 TTL, exposure on film works as intended, and compensation is confirmed in both directions. I judged this on the developed film, not with an instrument. I haven't shot film on the CLE yet.

![Compensation on film: 0, −1, −2, −3](img/compensation.jpg)

M6 TTL, ISO 100. Four frames in a row, only the compensation changed. I converted the raw scans with one identical tone curve for all four, so the differences you see are on the negative.

Plus needs power in reserve. At the small apertures of this first roll the flash was already at full power, so plus had nothing left to add. If plus does nothing, open the aperture or go closer.

## 8. Guide number

Not my measurements. The distances on the screen are built on these:

- [Digital Camera World's lab test](https://www.digitalcameraworld.com/cameras/flashguns/godox-it30-pro-review) of the Sony version: about 11 at ISO 100, with a Sekonic meter at 1 m, against Godox's 15. The diffusion panel cost about 1 stop.
- [A meter test on Reddit](https://www.reddit.com/r/AnalogCommunity/comments/1oecd3z/godox_it30_pro_and_im30_measured_guide_numbers/): about 10 bare and about 7 with the diffuser, with a Sekonic L-858D at 1 m. I know these figures only from search extracts.

The firmware uses 10.5 and 7.4, which is 1 stop apart. To use your own, change `GUIDE` and `GUIDE_WIDE` in [`src/build.py`](../src/build.py).
