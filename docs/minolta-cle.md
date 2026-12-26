[Home](../README.md) · [Install](install.md) · [Use](using-it.md) · [Safety](safety.md)
<br>Dive deeper: [Protocol](m6ttl-protocol.md) · [Measurements](measurements.md) · **CLE** · [Nikon](nikon-version.md) · [Firmware](firmware-internals.md) · [USB](update-protocol.md) · [Build](building.md)

# Minolta CLE

The CLE measures flash on the film too, but it is much simpler than the M6 TTL. It sends no data. It only gives a signal when there is enough light, on the same contact as the M6 TTL.

## Contacts

| Place, from above | Job | Same place on the M6 TTL |
|---|---|---|
| Centre | fires: camera pulls it to ground | X |
| Rear left | **ready**: the flash holds it high | B, DATA |
| Rear right | **stop**: the camera drives it high | C, CLOCK |
| Rails | ground | G |

The places and jobs are described in Minolta's CLE manual. A Leica foot reaches both small contacts.

## What I measured on one CLE

| | |
|---|---|
| Stop direction | goes **high** |
| Stop voltage | 2.65 V alone, 2.45 V with the Godox connected |
| Stop timing | 0.16 to 1.2 ms after X with enough light |
| Stop length | about 22 ms, 54 ms after a long exposure |
| Same settings, flash on / off | 0.16 to 0.20 ms / over 1000 ms: the flash's light causes it |
| Dial at the manual 1/60 | **no stop, 8 of 8 shots** |
| Ready held high | the finder shows 60, but the camera does not reliably expose at 1/60 |
| After a shot | the stop line can go high again for up to 3 s: ignore it |

A few shots stopped later than their aperture should give. The test wiring was shaky, and I did not find out why.

## What the firmware does

- The CLE can't say what it is, so you pick **CLE** by hand.
- It works only while no camera has sent data since the flash was switched on. After an M6 TTL or a digital camera, switch the flash off and on.
- It holds the ready contact high.
- It ignores the stop line until about 0.12 ms after X, then cuts the burst when the line goes high. The earliest real stop came at 0.16 ms.
- If no stop comes, the burst ends at full power.

## Other Minolta cameras

The X-700 family uses the same kind of stop, according to Minolta's service manuals and [The Rokkor Files](https://www.rokkorfiles.com/TTL%20Flash.htm). Those cameras have a different shoe or contact layout to check, and I tried none of them.
