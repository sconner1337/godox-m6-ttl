<img src="docs/img/banner.svg" alt="Film TTL. The last flash that could do this on a Leica M6 TTL came out in 2009. Now a Godox iT30Pro can do it too." width="100%">

# Film TTL for the Leica M6 TTL and Minolta CLE

**[Install](docs/install.md)** · **[Use](docs/using-it.md)** · **[Safety](docs/safety.md)** · [Dive deeper](#dive-deeper)

<img src="docs/img/godox-on-m6ttl.jpg" alt="A Godox iT30Pro on a Leica M6 TTL. The screen shows M6 in red, ISO 100, compensation 0 and four distances." width="100%">

## What is it?

New firmware for a small flash, the **Godox iT30Pro L** (the version for Leica). With it, the flash does real film TTL on two film cameras: the **Leica M6 TTL** and the **Minolta CLE**.

These cameras measure the flash on the film while the shutter is open, and switch it off when there is enough light. New flashes don't support this any more. For the M6 TTL, the last one that did was the Leica SF 58 from 2009.

You install it over USB with Godox's own update program. You don't have to open the flash, and you can go back to Godox's firmware at any time.

## What you get

**On the M6 TTL**
- Real TTL, measured on the film.
- The flash reads the film speed from the camera.
- Compensation on the flash, from −3 to +3 stops.
- The screen shows how far the flash reaches at f/2, f/4, f/8 and f/16.
- The ready light in the viewfinder works.

**On the CLE**
- Real TTL, with the shutter dial at A.
- Measured with a light sensor: the camera switches the flash off, and gives more light at smaller apertures, as it should. Not shot with real film yet.

**On any camera**
- Manual mode shows the right distance for each aperture.
- The distances are based on the flash's measured power, not on Godox's figure, which is too high. They change by themselves when you flip in the wide panel.
- New, simpler screens.
- Touch is off while you shoot, so your forehead can't change the settings.
- Godox's own TTL, manual, Multi and wireless modes are still there.
- You can go back to Godox's firmware at any time.

## Does it work?

I've only tested it on film with the M6 TTL, and everything worked. On the CLE I measured that the camera switches the flash off, but I haven't shot film with it yet.

These are four frames of the same scene, shot with the M6 TTL. I only changed the compensation on the flash. They were scanned the same way, with nothing corrected:

<img src="docs/img/compensation.jpg" alt="The same scene four times, at compensation 0, -1, -2 and -3. Each frame is clearly darker than the one before." width="100%">

## What you need

A Godox **iT30Pro L**, the version for Leica. It fits both cameras.

Only have the Nikon version of the flash (iT30Pro N)? There is a **highly experimental** firmware to use it on the M6 TTL and the CLE. It does **not** add film TTL for Nikon cameras. Nobody has tried it on a real flash yet. [Read this first](docs/nikon-version.md). The other versions (C, F, O, S) are not supported.

## Install it

> **Read the [safety page](docs/safety.md) first.** This is unofficial and at your own risk. A flash holds about 300 volts.

1. Open **[this page](https://sconner1337.github.io/godox-m6-ttl/)**, download Godox's firmware and drop it there. You get the new firmware file.
2. Put it on the flash with **G3**, Godox's own update program.
3. Do the [first checks](docs/install.md#first-checks).

[All the steps](docs/install.md), including how to go back.

I can't offer the finished file directly. Most of it is Godox's own code, and that isn't mine to share.

## Dive deeper

You don't need any of this to use the flash.

| Page | What is in it |
|---|---|
| [The M6 TTL protocol](docs/m6ttl-protocol.md) | How the camera and the flash communicate. I couldn't find this written down anywhere |
| [Measurements](docs/measurements.md) | The numbers and recordings |
| [Minolta CLE](docs/minolta-cle.md) | How its signal works |
| [Nikon version](docs/nikon-version.md) | What it is and what I don't know |
| [Firmware](docs/firmware-internals.md) | What I changed and how it stays safe |
| [USB updates](docs/update-protocol.md) | How a file gets into the flash |
| [Building](docs/building.md) | Compile it yourself and run the tests |

## Help wanted

- Have an **iT30Pro N** and an M6 TTL or CLE? [Try the Nikon version](docs/nikon-version.md).
- Have a **Leica M7**? It isn't supported yet. If you also have the flash, open an issue.

[Open an issue](https://github.com/sconner1337/godox-m6-ttl/issues) and tell me how it went.

## Licence and thanks

Free for anything that isn't commercial: [PolyForm Noncommercial 1.0.0](LICENSE.md). You may not sell it or charge for installing it.

This builds on [Rotor-Pro/it30pro-analog](https://github.com/Rotor-Pro/it30pro-analog), which worked out how the iT30Pro's firmware is put together. More in [NOTICE.md](NOTICE.md).

Godox, Leica, Minolta and Nikon have nothing to do with this project.

## ☕ Buy me a coffee

This is free and will stay free. If it helped you, **[you can buy me a coffee](https://buymeacoffee.com/sconner0)**. Thank you!
