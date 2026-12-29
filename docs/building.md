[Home](../README.md) · [Install](install.md) · [Use](using-it.md) · [Safety](safety.md)
<br>Dive deeper: [Protocol](m6ttl-protocol.md) · [Measurements](measurements.md) · [CLE](minolta-cle.md) · [Nikon](nikon-version.md) · [Firmware](firmware-internals.md) · [USB](update-protocol.md) · **Build**

# Building from source

You only need this to change something. To install, use [install.md](install.md).

1. Install Python 3 with `pip install pillow`, and the [Arm GNU Toolchain](https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads) (`arm-none-eabi`).
2. Put Godox's `iT30ProL_V1.01.bin` and `iT30ProN_V1.02.bin` into `firmware/stock/`.
3. Run:

```bash
python src/build.py L N
```

If the tools are not on your PATH, set `ARM_PREFIX`, for example `ARM_PREFIX=/opt/arm/bin/arm-none-eabi-`.

The result goes to `out/`. The script says whether it is the published build, byte for byte. I used toolchain 14.2.Rel1 and Pillow 13.0; other versions may give other bytes.

| Folder | |
|---|---|
| `src/leica/`, `src/nikon/` | the hot-shoe chip's code for each version |
| `src/shared/` | the main chip's code, screens and fonts |
| `src/models/` | addresses in Godox's firmware |
| `src/build.py` | puts it together and checks every place it changes |

## Tests

```bash
pip install unicorn pillow capstone
python test/run.py
```

They run the finished firmware in an emulator: 535 checks, several minutes, all processor cores busy. Give names to run only some: `python test/run.py L-firing N-shoe`.

| Name | Checks | What |
|---|---|---|
| L-firing | 149 | burst, stop, limits, heat, lock, both chips together (M6 TTL & M7) |
| L-cle | 51 | CLE mode |
| L-screen | 107 | screens, wheel, touch, menus, settings, heap |
| N-firing, N-shoe, N-screen | 41, 71, 92 | the Nikon version: burst and heat, hot-shoe chip, screens, heap |
| standby | 24 | 8-second breathing standby LED, SysTick/IWDG safety, EXTI wake abort (L & N) |

The emulator can't show light, noise, voltages or timing at the real shoe.

`node test/page.js Godox_iT30proL_V1.01.zip` checks the web page's part.

## If you change the firing code

Run all tests. Then go in small steps on the real flash: start it alone, small pops, the camera without shots, and only then a shot. Measure the first bursts with a light sensor. Keep the burst limits.

To publish a change, update the checksum in `src/build.py`, then run it with `--write`. That rewrites the patch files and the page's data.
