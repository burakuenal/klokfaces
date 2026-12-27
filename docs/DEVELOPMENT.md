# Technical Notes

Hardware-verified constraints, binary encoding notes, and protocol details gathered while developing and testing watchfaces on a **Redmi Watch 2 Lite** (`M2109W1`, `midr.watch.k65a`, firmware `1.7.137`).

## Display geometry

- Native resolution: **320 × 360** pixels (RGB565 + 8-bit alpha mask per pixel).
- Physical glass bezel corner radius: **~54 px**. Edge-hugging corner labels and ticks should stay inside an inset rounded rectangle (`R ≈ 50 px`, margin `4–5 px`) to avoid clipping on the physical screen.
- Preview thumbnail stored inside every `.bin`: **178 × 200** pixels.

## Firmware constraints verified on hardware

| Constraint | Observed behavior on firmware `1.7.137` |
| --- | --- |
| Binary size | Files well above 500 KB install cleanly; hardware-tested up to **1.55 MB** (`779` upload chunks). |
| User watchface slots | Up to **8** user-installable slots alongside 4 non-deletable system faces. |
| Dynamic component cap (`ot3`) | Enforced at **`1 <= ot3 <= ~27`**. Purely static faces with `0` dynamic components are rejected (`last_fail`), and faces with `33` dynamic components were rejected. Pure analog dials work reliably by including a tiny opaque `DAY/DAY_OF_WEEK` anchor patch (`ot3 = 1`) beneath the hands. |
| Alpha compositing | True **8-bit per-pixel alpha** (`mask_bytes`) works for static layers, rotating hands (`RSS`), and digital tiles (`NSS0`, `NCS`, `SS`). |
| `values_ranges` semantics | Firmware selects the **first index `i` where `value <= values_ranges[i]`** (upper-bound matching), not lower-bound. |
| `DAY/DAY_OF_WEEK` indexing | `0 = Sunday`, `1 = Monday`, ..., `6 = Saturday`. |
| Whitelisted widget formats | `DAY/DAY_OF_MONTH` supports `FORMAT_IMAGE` (`SS`) with `values_ranges` as well as `FORMAT_DECIMAL_2_DIGITS` (`NSS0`). `TIME/MINUTE` rejects `FORMAT_IMAGE` (`SS`) and requires `FORMAT_DECIMAL_2_DIGITS`, `RSS`, or `RMSS`. `TIME/SECOND` supports both `RSS` (analog) and `FORMAT_DECIMAL_2_DIGITS` (`NSS0`). `STEPS/NORMAL` and `CALORIES/NORMAL` support `NCS` and `NSS`. |
| `RMSS` rotational masks | Full-screen `RMSS` sweeps clockwise from 12 o'clock; splitting `RMSS` into multiple clipped strips with negative pivots causes the firmware to fall back to a stock face. |

## Rebuilding watchfaces from source

Prebuilt `.bin` seed files in `faces/` can be uploaded immediately without compiling, or rebuilt via the unified multi-ecosystem pipeline:

```bash
./scripts/bootstrap.sh
.venv/bin/python -m klokfaces build --face bauhaus_mint --target all
.venv/bin/python -m klokfaces build --face desk_analog,desk_lcd --target all
```

For low-level Redmi Watch 2 Lite `.bin` experiments with upstream [Mino260806/miwtool](https://github.com/Mino260806/miwtool), the 4-line patch (`docs/patches/miwtool-numpy2-signed.patch`) fixes two issues on modern Python setups:
- Two's-complement encoding in `Encoder.writele` for signed negative `int16` fields.
- `np.uint8` instead of signed `np.byte` for alpha masks in `image.py` (fixes NumPy 2.x overflow errors on alpha values `> 127`).

## BLE V1 upload protocol

`klokfaces/ble/watchface_uploader.py` implements the encrypted Xiaomi BLE V1 protocol documented by Gadgetbridge:

1. **miwear-auth handshake (AES-CCM, 4-byte tag):** exchanges 16-byte app and watch nonces, derives session encryption/decryption keys via HKDF-SHA256, and verifies mutual HMACs on characteristics `0x0052` (write) and `0x0051` (notify).
2. **Watchface metadata request (`type=4`):** lists installed faces, deletes a slot if requested, and requests an install slot with the binary's ID, size, and CRC32.
3. **Chunked mass data upload (`0x0055`):** splits the payload into ~2044-byte parts framed across negotiated BLE MTU chunks, handling ACK/NACK and watch-requested selective chunk retransmissions. Note: firmware `1.7.137`'s `0x0055` chunk reassembler rejects or reboots on 1-chunk final parts (`<= 238 B`), so `watchface_uploader.py` enforces `always_chunk=True` and splits tiny final parts into at least 2 chunks.
4. **Flash verification & activation:** waits for `watchfaceInstallFinish` notification (`type=4, subtype=5`) and activates the newly installed ID.

## Running unit tests

```bash
.venv/bin/python -m klokfaces doctor
.venv/bin/python -m unittest discover -s tests -p "test_*.py" -v
```

The test suites verify the AES-CCM auth KDF and handshake, chunked upload framing with selective retransmission, binary header/preview integrity across all 95 curated watchfaces (151 EN/TR `.bin` files), multi-shape adaptation, OLED AOD OPR bounds, and all 12 store-free exporters.
