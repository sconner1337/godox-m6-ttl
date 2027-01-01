[Home](../README.md) · [Install](install.md) · [Use](using-it.md) · [Safety](safety.md)
<br>Dive deeper: **Protocol** · [Measurements](measurements.md) · [CLE](minolta-cle.md) · [Nikon](nikon-version.md) · [Firmware](firmware-internals.md) · [USB](update-protocol.md) · [Build](building.md)

# The Leica M6 TTL and M7 hot-shoe protocol

This is how the camera and the flash communicate. I couldn't find it written down anywhere, so I recorded it from my own M6 TTL and worked it out. The tools were a logic analyser, a voltage recorder and a small computer that pretends to be the flash.

How sure I am:

- **Measured**: seen on the real camera.
- **From firmware**: read in Leica's public updates for later digital cameras (M8, M9, S2, M240), which use an extended form of the same protocol. It fits what the M6 TTL does, but was not tested on it.
- **Unknown**: I don't know, and say so.

All byte values are hexadecimal. Bytes are counted from 1.

## Contacts

![Contacts](img/contacts.png)

Seen from above, lens side up. Positions are from the centre contact, good to about 0.3 mm.

| | Place | Name | Job | Driven by |
|---|---|---|---|---|
| X | centre | fire | The camera pulls it to ground to fire | flash holds it high (3.2 V) |
| C | rear right (+2.0 / −4.8 mm) | **CLOCK** | Clock, message headers, **and the TTL stop** | camera, rests low |
| B | rear left (−2.0 / −4.8 mm) | **DATA** | Data in both directions | rests high (3 V, from the flash) |
| A | front right (+2.0 / +3.5 mm) | – | Not used by the M6 TTL | nobody: it floats |
| G | rails | ground | | |

Everything runs at 3.3 V or less.

## Messages

The camera is always in charge of the clock. While its meter is awake it repeats this every 314 ms:

![One round of communication](img/round.svg)

- **Header:** CLOCK high for about **160 µs** = "I send". About **100 µs** = "you answer".
- **Clock:** about 27.7 kHz, 18 µs high, 18 µs low.
- **Bits:** least significant first. They change when CLOCK rises and are read when it falls. There are short pauses between bytes, up to 0.42 ms.
- There is no checksum: the camera accepts any bytes in the answer.

**Waking up:** CLOCK goes high for about 6 ms. 31.8 ms later the camera *asks first*, 25.6 ms after that it sends its first message, and 38.6 ms later it asks again. Then the 314 ms rhythm starts.

**Going to sleep:** CLOCK goes high for about 53 ms.

The camera stops sending 50 to 200 ms before a shot.

## Camera to flash: 10 bytes

Example: `00 20 00 24 00 00 00 D8 70 11`

| Byte | Meaning | How sure |
|---|---|---|
| 1 | Always 00. Later cameras send the aperture here | measured / from firmware |
| 2 | **Film speed**: `18` for ISO 100, 4 more per stop | measured |
| 3 | Always 00. Later cameras: focal length − 14 mm | measured / from firmware |
| 4 | Always **24**: high half 2 = manual exposure, low half 4 = M6 TTL | value measured, meaning from firmware |
| 5 | 00 or 04. 04 appears after most shots with a ready flash | measured, meaning not certain |
| 6 | Always 00 | measured, meaning unknown |
| 7 | Always 00. Later cameras: exposure compensation | measured / from firmware |
| 8 | **Shutter speed**, 4 per stop; bit 80 = slow enough for flash | measured |
| 9 | **Light meter**: 00 = very bright, FF = dark, 80 = correct exposure, `20` per stop | direction measured, scale from firmware |
| 10 | Flags 10, 08 and 01. Usually 11 or 19 | measured, meaning unknown |

Film speed (byte 2):

| ISO | 100 | 200 | 400 | 800 | 1600 | 3200 |
|---|---|---|---|---|---|---|
| Byte | 18 | 1C | 20 | 24 | 28 | 2C |

Shutter speed (byte 8):

| | 1/4 | 1/8 | 1/15 | 1/30 | flash mark (1/50) | 1/60 | 1/125 | 1/250 |
|---|---|---|---|---|---|---|---|---|
| Byte | CC | D0 | D4 | D8 | DA | 5C | 60 | 64 |

What the camera sends does not depend on the answer. 1,530 different answers changed nothing in its messages.

## Flash to camera: 6 bytes

**The answer that makes film TTL work: `30 60 00 14 00 00`** (flash ready) or `30 40 00 14 00 00` (still charging).

| Byte | Meaning | How sure |
|---|---|---|
| 1, high half | **Mode. 3 = film TTL.** See below | measured |
| 1, low half | Kind of flash, 0 = old. 0 with mode 3 works | from firmware |
| 2, bit 20 | **Flash ready**: steady bolt in the viewfinder | measured |
| 2, bit 40 | Exposure not OK, or nothing to report yet | measured |
| 2, bit 80 | Guide number not valid | from firmware |
| 3 | **Compensation**: bit 20 = *less* light, low 5 bits = sixths of a stop | measured |
| 4 | Guide number in metres. `14` = 20, the only value I tried with mode 3. The Godox's real one is 15 | from firmware |
| 5 | Strobe rate; bit 40 = a longer answer is available | from firmware |
| 6 | Strobe count | from firmware |

Compensation examples: `06` = +1 stop, `0C` = +2, `12` = +3, `26` = −1, `2C` = −2, `32` = −3.

### Modes

| Mode | Meaning | Does the M6 TTL send a stop? |
|---|---|---|
| 0 | automatic | Its light circuit opens (torch test). Not tried with a flash |
| 1 | manual | No |
| 2 | strobe | Not tested |
| **3** | **film TTL** | **Yes** |
| 4 | unknown | No |
| 5 | digital TTL with high-speed sync. **This is what a stock Godox says** | No |
| 6 | unknown | No |
| 7 | digital TTL | No |

Modes 4 to 7 were tried mostly in steady light, brighter than the film needed; 1, 5 and 6 also with a real flash. The names of 0, 1, 2, 5 and 7 are from firmware. Mode 3 is the only thing that mattered: a stock Godox announces mode 5, which did not exist in 1998, so the camera never opens the stop line for it.

### The bolt in the viewfinder

| Answer | Bolt |
|---|---|
| Bit 20 of byte 2 set | steady |
| Bit 20 clear, but not all zeros | blinks |
| All zeros | off |
| After the shot: `5A 80` | fast blink = exposure correct, still charging |
| After the shot: `5A C0` | goes out = underexposed |

The two after-shot rows were measured with first byte `5A`, not with mode 3. My firmware always leaves bit 40 set, so it never reports a correct exposure.

A steady bolt does **not** prove that TTL works. Simple flashes light it too.

## The stop

![One shot](img/shot.svg)

1. The shutter opens and the camera pulls X low.
2. The flash fires.
3. When the film has had enough light, the camera drives **CLOCK high, about 3.0 V**. That is the stop.
4. CLOCK falls again about 2.74 ms after X. If the stop came late, it stays high somewhat longer.

Measured with a flash at full power, a wall at 1.5 m and a dim room:

| Answer | Setting | Stop, after X |
|---|---|---|
| `30 60 00 14 00 00` | ISO 400, f/4 | 0.129 ms |
| the same | the same again | 0.130 ms |
| `5A E0 00 1E 40 81` (stock Godox) | ISO 400, f/4 | **none** |
| `30 60 00 14 00 00` | ISO 400, f/8 | 0.155 ms |
| the same | ISO 400, f/16 | 0.245 ms |
| the same | ISO 100, f/16 | 1.215 ms |
| the same | ISO 400, f/4, **lens cap on** | **none** |

If no stop comes, the flash gives its full power. That is normal for film TTL.

How long X stays low tells the same story: 43.2 ms after a normal stop, 49.0 ms without one in mode 3, 47.7 ms with the stock Godox answer.

## Build your own flash for it

The least a flash has to do:

1. Hold X and DATA high at 3.0 to 3.3 V.
2. On a 100 µs CLOCK pulse, send `30 60 00 14 00 00`, least significant bit first, one bit per clock. Only pull DATA low or let it go.
3. Fire when X goes low.
4. Cut the light when CLOCK goes high. Ignore spikes of about 2 µs: the tube's ignition makes noise.
5. End the burst by yourself after your full-power time.
6. Send `40` instead of `60` in byte 2 while charging.

[`hardware/xiao/main.py`](../hardware/xiao/main.py) does step 2 on a small RP2040 board.

## Leica M7 differences (measured on a real M7)

Captured directly on an iT30Pro L running the [read-only M7 diagnostic firmware](m7-diagnostic.md):

| Property | Leica M6 TTL | Leica M7 |
|---|---|---|
| Header pulse ("answer") | ~22 counts (~100 µs) | **19 counts** (~86 µs) |
| Header pulse ("camera sends") | ~35 counts (~160 µs) | **35 counts** (~160 µs) |
| Camera → flash length | 10 bytes | **12 bytes** (first 10 follow the same layout) |
| Byte 2 (ISO) | `18` = ISO 100, `20` = ISO 400 (+4/stop) | **Same** (`18` = ISO 100, `20` = ISO 400) |
| Byte 4 (mode + camera ID) | `24` (Manual + M6 TTL ID `4`) | **`25`** (Manual and `B` Bulb + M7 ID `5`) / **`15`** (`AUTO` Aperture Priority + M7 ID `5`) |
| Byte 6 | `00` | **`80`** |
| Byte 8 (shutter speed) | `DA` at 1/50, `60` at 1/125 | **Same** (`DA` at 1/50 and `AUTO`, `60` at 1/125); **`01`** at `B` (Bulb) |
| Byte 10 | `11` or `19` | `11` (Manual), `13` (`AUTO`) |
| Flash → camera TTL reply | `30 60/40 comp 14 00 00` | **Same** (`30 60/40 comp 14 00 00`) |
| TTL stop (quench) | CLOCK driven high (~3 V) | **Same** (verified on a real M7) |

## Not known

- Bytes 5, 6 and 10 of the camera (and bytes 11–12 on the M7).
- Whether the Leica M7 asserts the CLOCK TTL stop pulse during a `B` (Bulb) exposure (handshake captured: `B4 = 25`, byte 8 = `01`; firing quench in `B` not yet tested).
- Modes 0 and 2 with a real flash.
- Whether the Leica R8/R9 behave the same.
- How other M6 TTL and M7 bodies compare.
