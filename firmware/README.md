# Firmware

`patches/` holds the changes for each version as readable JSON: the chip, the address, why the place is changed, and the new bytes. Godox's own code is not here.

| Flash | Godox's file | Status |
|---|---|---|
| iT30Pro L (Leica) | [Godox_iT30proL_V1.01.zip](https://www.godox.com/Downloads/Godox_iT30proL_V1.01.zip) | tested on a real flash |
| iT30Pro N (Nikon) | [Godox_Firmware_iT30ProN_V1.02.zip](https://www.godox.com/Downloads/Godox_Firmware_iT30ProN_V1.02.zip) | **highly experimental**, never run on a real flash |

To install, follow [docs/install.md](../docs/install.md).

## Checksums (MD5 of the whole `.bin`)

| File | MD5 |
|---|---|
| Godox's `iT30ProL_V1.01.bin` | `0141cb729796a76ea624df3811ebfba8` |
| `iT30ProL_V1.01_film-ttl.bin` | `db438aa6f080fead7de34c62eee0cc27` |
| Godox's `iT30ProN_V1.02.bin` | `eddf47c2294b5cb00e3f3f53aaca42cf` |
| `iT30ProN_V1.02_film-ttl.bin` | `7347927f4050f569560ec3bcd08a13b4` |

The page and `tools/patch.py` give you a file only when it has exactly this checksum.

The L version with this checksum is the one on my flash. The TTL measurements were made with an earlier build that showed longer distances; everything that fires, stops and charges is the same in both, byte for byte.

## `stock/`

Only for building from source and for the tests: put Godox's two `.bin` files in `firmware/stock/`. Git ignores them. Don't add them to a pull request.
