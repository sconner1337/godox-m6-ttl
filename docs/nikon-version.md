[Home](../README.md) · [Install](install.md) · [Use](using-it.md) · [Safety](safety.md)
<br>Dive deeper: [Protocol](m6ttl-protocol.md) · [Measurements](measurements.md) · [CLE](minolta-cle.md) · **Nikon** · [Firmware](firmware-internals.md) · [USB](update-protocol.md) · [Build](building.md)

# Nikon version (iT30Pro N): highly experimental

> **Nobody has ever run this on a real flash.** It has only passed tests in an emulator. It could misfire, or damage your flash or camera.

**What it is:** for people who own the Nikon version of the flash (iT30Pro N, Godox firmware V1.02) and want to use it on a Leica M6 TTL or Minolta CLE. It has the same M6 TTL and CLE modes and screens as the Leica version (Leica M7 mode is currently only on the Leica version).

**What it isn't:** film TTL for Nikon cameras. It doesn't add TTL or D-TTL for older Nikons.

**Why Nikon:** besides Leica's, it is the only foot whose pins should reach the right contacts on both cameras. On the CLE it is a close call.

**What I don't know:**

- Whether the foot is wired inside the way I worked out from Godox's program. If not, the camera and the flash can't communicate.
- Whether the pins really touch.
- Whether everything still works on a digital Nikon.
- How the pictures come out.

If the camera's stop signal doesn't reach the flash, CLE mode gives full power on every shot. If the flash gets nothing at all from the camera, M6 mode gives only a tiny pop.

## If you want to try it

1. Read [safety.md](safety.md) and keep Godox's own file for the way back.
2. [Install it](install.md) and do the first checks there, in order.
3. The deciding test: a near white wall at f/4, then the same with the lens cap on. The first flash must be clearly weaker. If both are full power, don't use it.

Then please [tell me](https://github.com/sdierauf/godox-m7-m6-ttl/issues) how it went, good or bad.
