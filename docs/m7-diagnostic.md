# Leica M7 Read-Only Diagnostic Guide

This guide walks through flashing a safe, **read-only diagnostic firmware** onto your **Godox iT30Pro L** so you can capture the Leica M7's hot-shoe protocol bytes directly on the flash screen—no logic analyzer or extra hardware required.

## Safety

- **Firing, quenching, charging, overheat protection, and the reply payload (`5A E0 00 1E 40 81`) are 100% untouched stock Godox V1.01.** (Only the header pulse-decoder windows are widened to `14–27` / `28–42`, so the flash can decode pulses that stock V1.01 mostly ignores.)
- **When in TTL mode** (the only mode where the `M7 DIAG` card is displayed), pressing the shutter or TEST button only fires Godox's normal 26 µs TTL pop. If you switch to **M** or **Multi**, the diagnostic overlay hides so Godox's stock screen and power level remain visible (and stock manual/multi firing applies).
- Touch input is disabled on the `M7 DIAG` screen so taps or forehead contact cannot silently change settings or pull down the panel. Use the physical **MENU** button to open or close the panel.
- Switch the flash **off** before sliding it onto or off the camera ([safety.md](safety.md)).
- You can revert to Godox's stock firmware at any time (see [Going back to stock](#going-back-to-stock)).

## Prerequisites & building the diagnostic firmware

1. Put Godox's stock `iT30ProL_V1.01.bin` (MD5 `0141cb729796a76ea624df3811ebfba8`) into `firmware/stock/` (see [firmware/README.md](../firmware/README.md)).
2. Build the read-only diagnostic firmware (requires the Arm GNU toolchain, see [building.md](building.md)):

```bash
python tools/build_m7_diag.py
```

This creates `out/iT30ProL_V1.01_m7-diag.bin` (MD5 `d5345c72db2b10ed69041eb829be22aa`).

| File | Purpose |
|---|---|
| `tools/build_m7_diag.py` | Script that builds the diagnostic `.bin` from stock |
| `firmware/stock/iT30ProL_V1.01.bin` | Original Godox V1.01 stock firmware (MD5 `0141cb729796a76ea624df3811ebfba8`, not in git) |
| `out/iT30ProL_V1.01_m7-diag.bin` | Built diagnostic firmware (MD5 `d5345c72db2b10ed69041eb829be22aa`, generated locally) |

---

## Step 1: Flash the diagnostic firmware

![Step 1: Enter Upgrade mode and verify TTL & Wireless OFF](img/m7-diag-upgrade.svg)

1. **Put the iT30Pro L into update mode:**
   - Switch the flash **off** (long-press the green `⏻/⚡` power button until the screen goes dark).
   - Hold the physical **MENU** button and plug in a **data-capable** USB-C cable (many cables are charge-only).
   - Keep holding until the screen displays **`Upgrade`**.

2. **Write the firmware** using either option below:

   **Option A — Python flasher (terminal)**
   Make sure Godox G3 is **completely closed** (including the menu bar—on macOS it locks the USB device while open), then run from this repo folder:
   ```bash
   python tools/flash.py out/iT30ProL_V1.01_m7-diag.bin --send
   ```
   Wait ~20 seconds until it prints `the flash confirmed every part`.

   **Option B — Godox G3**
   - Download/open [Godox G3](https://www.godox.com/firmware-launcher-installers/).
   - Click **Local File** and select `out/iT30ProL_V1.01_m7-diag.bin`.
   - Click **Update** and wait until G3 reports success.

3. **Unplug the USB cable and power the flash on.**
   - Unlock the screen on power-on (swipe right or turn the top dial).
   - Once `M7 DIAG` appears, **touch is disabled on the main screen**; press the physical **MENU** button to open or close Godox's stock icon-only panel (touch works normally inside the panel).
   - Confirm the bottom-right tile shows **`TTL`** (tap it to cycle modes if not) and that Wireless is **off** (top-left radio antenna icon `((•))`; swipe the panel down if needed to verify Wireless role is off—when off, `M7 DIAG` appears on the main TTL screen with no `S`/`R` wireless icon).
   - Close the panel with physical **MENU**. On the main TTL screen you should see **`M7 DIAG  P:0  WAIT`** with 5 lines of values underneath.

### Step 1 troubleshooting
- **`Upgrade` doesn't appear:** Confirm the flash was fully powered off first, hold **MENU** *before* plugging in USB-C, and try a different data USB-C cable (or a direct Mac port rather than a hub).
- **`tools/flash.py` fails on macOS** (`no flash in update mode found` or open error): Quit Godox G3 completely, verify the screen still shows `Upgrade`, or switch to **Option B (Godox G3)**.
- **Update interrupted:** The bootloader in `Upgrade` mode is never overwritten—switch off, hold **MENU** while plugging in USB-C, and re-flash either the diagnostic `.bin` or `firmware/stock/iT30ProL_V1.01.bin`.

---

## What the screen shows

![What the diagnostic screen shows: idle WAIT vs. active on Leica M7](img/m7-diag-screens.svg)

```text
M7 DIAG  P:12  OK         <- P = CLOCK pulse counter (0..255); OK once byte 4 != 00
1-5: 00 20 00 15 00       <- Camera bytes 1..5 (hex)
6-A: 00 00 DA 80 11       <- Camera bytes 6..10 (hex)
B4:15 ISO:20/400 RX:10    <- Byte 4 (camera ID + mode), Byte 2 (hex/decoded ISO), max RX bytes
PS:22  PL:34  LAST:80     <- Measured CLOCK pulse widths in ~4.5 µs counts (decimal)
```

- **`P`**: increments on every CLOCK header/wake pulse (`>= 6` counts) from the camera. If this stays `0`, the flash is not seeing any signal on the CLOCK pin.
- **`B4`**: camera byte 4 (high nibble = exposure mode, low nibble = camera model ID; on the M6 TTL this is always `24`).
- **`ISO`**: camera byte 2 in hex followed by the decoded film speed using Leica's scale (`18/100`, `1C/200`, `20/400`, +4 per stop; shows `00/--` while waiting, or `xx/UNK` if outside ISO 6–6400).
- **`RX`**: maximum number of SPI bytes received in a single camera message since power-on (high-water mark, decimal; on the M6 TTL this is `10`).
- **`PS` / `PL` / `LAST`**: measured CLOCK pulse widths in ~4.5 µs counts (decimal): last short pulse (`6–27`), last long pulse (`28–79`), and most recent pulse (`6–80`; wake pulses cap at `80`). On the M6 TTL, `PS ≈ 22` and `PL ≈ 35`.
- *(Note: If the flash's side wide-panel diffuser lever is slid to `W`, a `[W]` icon also appears next to the battery in the top bar—this is normal and does not affect readings.)*

---

## Step 2: Record readings on your Leica M7

![Step 2: Mount on Leica M7 and half-press to read](img/m7-diag-camera.png)

You do **not** need film loaded and do **not** need to fire the shutter—just **half-press the shutter button** to wake the M7's meter.

1. Switch the flash **off**, slide it firmly onto the M7 hot shoe, and switch the flash **on** (unlock, and confirm green **`TTL`** in the top-left corner and `M7 DIAG` showing).
2. Rotate the M7's **ON/OFF collar around the shutter release button to ON** (so the red OFF dot is covered), and leave the rear dial's outer **exposure compensation ring at `0`**.
3. For each camera setting below, **half-press** the M7 shutter button (wait ~1 second for readings to settle), then either snap a phone photo of the flash screen or fill in the table.
   - **Watch `P` increment on each half-press:** the screen holds the last received bytes until a new message arrives. If `P` does **not** increase on a setting (for example `B`), the M7 is not transmitting on that setting and the displayed bytes are left over from the previous test—just note `"P unchanged"`.
   - **Easy photo tip:** readings stay latched on the flash screen after you release half-press (and the M7 meter stays awake for ~12 s), so you don't need to hold the shutter button while taking a phone photo.

| # | M7 Setting | `1-5:` | `6-A:` | `B4` | `ISO` | `RX` | `PS / PL / LAST` | `P` |
|---|---|---|---|---|---|---|---|---|
| 1 | Manual **1/50** (⚡), **ISO 400** | `00 20 00 25 00` | `80 00 DA AF 11` | `25` | `20/400` | `12` | `19 / 35 / 35` | `157` |
| 2 | Manual **1/125**, **ISO 400** | `00 20 00 25 02` | `80 00 60 B8 11` | `25` | `20/400` | `12` | `19 / 35 / 19` | `103` |
| 3 | **`AUTO`** (Aperture Priority), **ISO 400** | `00 20 00 15 02` | `80 00 DA 80 13` | `15` | `20/400` | `12` | `19 / 35 / 19` | `26` |
| 4 | Manual **1/50** (⚡), **ISO 100** | `00 18 00 25 02` | `80 00 DA BE 11` | `25` | `18/100` | `12` | `19 / 35 / 19` | `157` |
| 5 | **`AUTO`**, **ISO 100** | *(not needed — `15` & `18/100` already verified)* | | | | | | |
| 6 | **`B`** (Bulb), **ISO 400** | `00 20 00 25 02` | `80 00 01 80 11` | `25` | `20/400` | `12` | `19 / 35 / 19` | `193` |

### Step 2 troubleshooting
- **`M7 DIAG` screen isn't showing:** Press the physical **MENU** button and make sure the bottom-right tile is **TTL** (not M or Multi) and Wireless is off.
- **`P` stays `0`:** Confirm the M7's shutter-release collar is switched **ON** (red OFF dot covered), the M7 has working batteries, and its viewfinder meter LEDs light up on half-press. Switch the flash off, re-seat it firmly in the hot shoe, and turn it back on.
- **`P` increments and `LAST` changes, but `RX` stays `0`:** Still a very useful result! Record `PS`, `PL`, and `LAST`—it means the M7's header pulse widths fall outside the M6 TTL windows (`14–27` / `28–42`), and those counts tell us the exact windows to use.
- **Screen goes to sleep:** Turn the dial/wheel on the flash, press **SET**, or half-press the M7 shutter button.

---

## Step 3: Flash and test the Leica M7 film-TTL firmware (Verified working)

With the M7 readings above (`B4 = 0x25` Manual / `0x15` `AUTO`, standard Leica ISO encoding, `RX = 12` bytes, `PS = 19` / `PL = 35` counts), the film-TTL firmware (`out/iT30ProL_V1.01_film-ttl.bin`, published MD5 `414c733e06a7a3084274b06d0cdd7d30`) has been built with a dedicated **`M7`** mode (`TTL > M6 > M7 > CLE > M > Multi`) and **verified working on a real Leica M7 + Godox iT30Pro L**.

1. **Rebuild (optional) and flash `out/iT30ProL_V1.01_film-ttl.bin`:**
   ```bash
   python src/build.py L
   python tools/flash.py out/iT30ProL_V1.01_film-ttl.bin --send
   ```
   *(Or load `out/iT30ProL_V1.01_film-ttl.bin` in Godox G3 via **Local File → Update**.)*

2. **Select `M7` mode:**
   - Power on the flash, unlock, press physical **MENU**, tap **Mode** until it reads **`M7`**, confirm Wireless is **off**, and press **MENU** to close.
   - Switch the flash **off**, mount it on the M7, and switch it **on**.

3. **First checks on the Leica M7 (before loading film):**
   - **Half-press check (Manual 1/50 and `AUTO`):** `M7` in the top-left should turn **red**, `ISO` should match your M7's dial (updates live as you change ISO), and the viewfinder lightning bolt should glow **steady** when charged (and blink while charging).
   - **Quench check (proves the M7 is actually stopping the flash via CLOCK):**
     1. Set M7 to **Manual 1/50** (and repeat on **`AUTO`**), **ISO 400**, lens at **f/2 or f/4**, flash compensation at **`0`**.
     2. Hold a white wall or sheet of paper ~0.5–1 m in front of the lens and fire a shot (with empty camera or back closed): the flash should give a **short, quiet pop** and recycle almost immediately.
     3. Put the **lens cap on** (no light reaches the film plane) and fire again: the flash should give a **much brighter, louder full-power burst** and take noticeably longer to recycle (~1–1.5 s).
   - **Compensation check:** Turn the wheel to `-2.0` vs `+2.0` at ~1 m on a wall; `-2.0` should be visibly dimmer / shorter than `+2.0`.
   - **Note on `B` (Bulb):** Captured diagnostics confirm `B` sends `B4 = 0x25` (same as Manual, with shutter byte 8 = `0x01`), so `M7` mode already recognizes the M7 on `B` and talks film TTL; live quench firing in `B` has not been tested yet.

---

## Going back to stock

To restore Godox's original V1.01 firmware at any time:

1. Switch the flash **off**, hold **MENU**, and plug in USB-C (`Upgrade`).
2. Flash `firmware/stock/iT30ProL_V1.01.bin` using either:
   ```bash
   python tools/flash.py firmware/stock/iT30ProL_V1.01.bin --send
   ```
   or Godox G3 (**Local File** → `firmware/stock/iT30ProL_V1.01.bin` → **Update**).
