[Home](../README.md) · [Install](install.md) · **Use** · [Safety](safety.md)

# Using it

Press **MENU**, then tap the mode button until you see the mode you want: TTL, **M6**, **M7**, **CLE**, M or Multi. Press MENU again to close. The flash remembers the mode when you switch it off.

- **Touch is off on the main screens.** My forehead kept changing the settings. Touch still works in the menus.
- **Keep wireless off** in M6, M7 and CLE mode. With wireless on, the camera can't control the flash.
- Read the [five rules](safety.md#rules-while-this-firmware-is-on-the-flash) once. They matter in daily use.

## M6: for the Leica M6 TTL

<img src="img/screen-m6.svg" alt="M6 screen" width="352">

1. Set the shutter to 1/50 (the flash mark) or slower.
2. Tap the shutter button. **M6** turns red, and the film speed from the camera appears.
3. Pick an aperture. The four numbers are how far the flash reaches. Anything closer is fine.
4. Wait for the lightning bolt in the viewfinder, and shoot.

Turn the **wheel** for compensation, from −3 to +3 stops. Plus only helps if the flash has power left. If it does nothing, open the aperture or go closer.

After a shot, ignore the bolt. The flash doesn't tell the camera if the exposure was right.

Very close, with the aperture wide open, the picture may come out a little too bright. The flash can't get any shorter. I estimate half a stop at 1.5 m, f/4 and ISO 400.

## M7: for the Leica M7

Works the same way as **M6**, in both **Manual** (`1/50` or slower) and **`AUTO`** (aperture priority):

1. Set the shutter dial to `1/50` (the flash mark) or slower, or **`AUTO`**.
2. Half-press the shutter button. **M7** turns red, and the film speed from the camera appears.
3. Pick an aperture. The four numbers are how far the flash reaches. Anything closer is fine.
4. Wait for the lightning bolt in the viewfinder, and shoot.

Turn the **wheel** for compensation, from −3 to +3 stops. After a shot, ignore the bolt (as on the M6 TTL, the flash leaves the exposure-OK bit unset). Note: `B` (Bulb) sends the same camera-mode byte (`0x25`) as Manual (with shutter byte `0x01`), so `M7` turns red and talks film TTL on `B`; live quench firing in `B` has not been tested yet.

## CLE: for the Minolta CLE

<img src="img/screen-cle.svg" alt="CLE screen" width="352">

1. Set the shutter dial to **A**. At 60 you get full power every time.
2. Pick an aperture and shoot.

The CLE can't send its film speed, so there are no distances and no compensation on the flash. To compensate, turn the film speed dial on the camera.

If the flash is too weak for the scene, the CLE keeps the shutter open longer. Watch out for blur.

## M: manual, for any camera

<img src="img/screen-m.svg" alt="M screen" width="352">

Set the power with the wheel. The four numbers are the right distance for each aperture. They use the last film speed an M6 TTL or M7 sent, or ISO 100.

## TTL and Multi

These are Godox's own modes, with new screens. I haven't tried them on a digital Leica with this firmware.

[See all screens](img/screens-all.png)

## Where the distances come from

Godox says the guide number is 15 (metres, ISO 100). People who measured it got less:

| | Normal | Wide panel in |
|---|---|---|
| Digital Camera World, lab test | 11 | about 1 stop less |
| Meter test on Reddit | about 10 | about 7 |
| **Used on the screen** | **10.5** | **7.4** |

So the flash shows shorter distances than Godox's figure would give. I haven't measured my own flash. [Sources](measurements.md#8-guide-number)
