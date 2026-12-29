[Home](../README.md) · **Install** · [Use](using-it.md) · [Safety](safety.md)

# Install

It takes about ten minutes. You need:

- the flash. Look at the letter after "iT30Pro": **L** is tested. **N** is highly experimental, so [read this first](nikon-version.md). The others are not supported.
- a computer with Windows or macOS
- a USB cable that carries data. Many only charge.

Read the [safety page](safety.md) before you start.

## 1. Make the file

1. Open **[this page](https://sdierauf.github.io/godox-m7-m6-ttl/)**.
2. Click the button for your flash. This downloads Godox's own firmware.
3. Drop that file on the page, then save the new one: `iT30ProL_V1.01_film-ttl.bin`.

Nothing is uploaded. The page works on your own computer, and checks that the new file is exactly right.

## 2. Put it on the flash

1. Get **G3**, Godox's update program, from [Godox](https://www.godox.com/firmware-launcher-installers/) and open it.
2. Switch the flash off. Hold **MENU** and plug in the USB cable. The flash shows "Upgrade".
3. In G3, press **Local File** and choose the new file.
4. Press **Update**. Leave the cable in until G3 says it worked.
5. Unplug the flash and switch it on.

I installed mine exactly this way.

## First checks

Do 1 and 2 first. Then do 3 and 4 for the M6 TTL or M7, or 5 for the CLE. If a check fails, stop there.

| # | Do this | It should |
|---|---|---|
| 1 | No camera yet. Press MENU and tap the mode button through all six modes (`TTL → M6 → M7 → CLE → M → Multi`). Switch the flash off and on in M6 or M7 | come back in the mode you left it in |
| 2 | Press the green button in M at 1/128, then in TTL, M6, M7 and CLE. Then **switch the flash off** | only give small flashes. If you get a bright one, don't use it |
| 3 | **M6 TTL / M7:** slide the flash on and switch it on. Pick M6 (or M7) and tap the shutter button | show M6 (or M7) in red, and the film speed from the camera |
| 4 | **M6 TTL / M7:** use scrap film (or an empty camera with the back closed), a dim room and a white wall 1.5 m away. ISO 400, 1/30 (or 1/50 / `AUTO` on M7). Shoot at f/4, at f/16, and with the lens cap on | get clearly brighter each time |
| 5 | **CLE:** slide the flash on and switch it on. Pick CLE, dial at **A**, ISO 400. Then shoot as in 4 | get clearly brighter each time |

Check 4 or 5 shows that the camera controls the flash. If all three flashes look the same, look under [Problems](#problems).

Then read [how to use it](using-it.md), and shoot a test roll before anything important.

## Going back

Unzip Godox's file and install the `.bin` inside with G3, the same way. I've done this, and the flash was back to normal.

## Problems

| Problem | Try this |
|---|---|
| The page doesn't take the file | Use Godox's file just as you downloaded it. Only L V1.01 and N V1.02 are supported |
| G3 doesn't find the flash | Switch the flash off, hold MENU, and only then plug it in. Try another cable |
| The flash doesn't start | Hold MENU while you plug it in, and install again |
| M6 or M7 stays grey | Tap the shutter button. Push the flash all the way in. Clean the contacts. Switch the flash off and on |
| Dark frames in M6 or M7 | Is wireless off? Is the shutter at 1/50 or slower (or `AUTO` on M7)? Is your subject within the distance on the screen? |
| CLE says "Switch the flash off and on" | It was on another camera before. Do what it says |
| Full power every time on the CLE | Is the dial at A? Is the flash pushed all the way in? |

## Without the page or G3

Only for Linux, or if G3 doesn't work. You need Python 3.

```bash
git clone https://github.com/sdierauf/godox-m7-m6-ttl
cd godox-m7-m6-ttl
python tools/patch.py path/to/Godox_iT30proL_V1.01.zip
pip install hidapi
python tools/flash.py iT30ProL_V1.01_film-ttl.bin
```

The last command only checks the file. To write it, put the flash in update mode (off, hold MENU, plug in), close G3, and add `--send`:

```bash
python tools/flash.py iT30ProL_V1.01_film-ttl.bin --send
```

It takes about 20 seconds. I used this for the earlier versions.

**Linux** lets only root open the flash. Allow it once:

```bash
sudo cp tools/70-godox-update.rules /etc/udev/rules.d/
sudo udevadm control --reload && sudo udevadm trigger --subsystem-match=hidraw
```
