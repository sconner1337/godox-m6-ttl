[Home](../README.md) · [Install](install.md) · [Use](using-it.md) · **Safety**

# Safety

Please read this before you install anything.

I have tested this on **one** iT30Pro L. Nobody has tested the N version. You do this at your own risk, and it may void your warranty.

## Never

- **Never open the flash.** It holds about 300 volts. That can kill you, even when the flash is switched off.
- Never fire it close to someone's eyes, or against skin or cloth.
- If you connect your own wires to the camera, never put more than 3.3 volts on its small contacts.

## Rules while this firmware is on the flash

1. **Switch the flash off before you slide it on or off a camera.** It remembers the last camera it was on. In CLE mode, a contact that touches metal can set off a full flash.
2. **Pick the right mode.** M6 for the M6 TTL, M7 for the Leica M7, CLE for the CLE. In plain TTL, a film camera only gets a tiny flash and the frame will be dark. M works on all three.
3. **Leave CLE mode when you take the flash off the CLE.** In CLE mode, any camera that sends no signal gets full power every time.
4. **On the CLE, set the shutter dial to A.** At 60 it sends no signal, so you get full power.
5. **Wait a second after a shot before you change the mode.** Otherwise it could fire twice.

## Stop using it if

- it fires twice, or by itself,
- it gives a bright flash in the [first checks](install.md#first-checks), where only small ones should come,
- it doesn't charge again after a shot,
- it stays frozen for more than 10 seconds,
- it gets very hot, or smells.

Switch it off. If it won't switch off, put it on something that can't burn and stay away from it. The battery is built in. Don't open it.

## What can go wrong

| | What | What helps |
|---|---|---|
| Most likely | A wrong exposure, or a full flash you didn't expect | The rules above |
| Possible | The flash freezes | It should restart by itself after 1 to 3 seconds. I saw this in the code, but haven't seen it happen |
| Possible | An update stops half way and the flash doesn't start | Hold MENU while you plug it in, and install again. This should work, but I haven't had to try it |
| Unlikely, but serious | The flash is damaged | Every flash ends by itself, even if the camera sends no signal: after 2.99 ms, or 0.495 ms with the wide panel. That is just under Godox's own full power |

If the program failed in the middle of a flash, all the stored energy could go through the tube at once. I haven't seen that happen, but I can't rule it out.

## Your camera

All the signals measured were 3.3 volts or less, and the tested cameras are fine. That is still only one M6 TTL, one M7, and one CLE. As far as we know, Leica no longer repairs the electronics of the M6 TTL.
