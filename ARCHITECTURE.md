# Klokfaces Architecture

Technical architecture of **Klokfaces** — a universal, face-first watchface compilation and distribution pipeline designed to ship every watchface across **12 smartwatch ecosystems / 50 active profiles / 166+ models** with direct local installation.

## 1. End-to-End Pipeline

```text
  ┌──────────────────────────────────────────┐   ┌──────────────────────────────────────────┐
  │ 151 Prebuilt Canonical .bin Seeds        │   │ Native 4x-Vector Procedural Adapters     │
  │ (95 Faces · EN + TR localized binaries)  │   │ (29 Bauhaus, 30 Calendar-Drum,           │
  │                                          │   │  15 Monochrome Calendar, 2 Industrial,   │
  │                                          │   │  Riviera Maritime, minimal_60,           │
  │                                          │   │  azure_sweep, ultratr, divers, utility)  │
  └───────────────────┬──────────────────────┘   └────────────────────┬─────────────────────┘
                      │ `klokfaces/ingest/miwtool_bin.py`             │ (works with or without
                      │ (~16 ms/face NumPy RGB565+Alpha unpacker)     │  prebuilt .bin on Day 1!)
                      ▼                                               ▼
             ┌─────────────────────────────────────────────────────────────────┐
             │               KlokFaceIR (`klokfaces/core/ir.py`)               │
             │  StaticLayer · AnalogHandLayer · DigitalNumberLayer             │
             │  ImageListLayer · RotationalMaskLayer                           │
             └────────────────────────────────┬────────────────────────────────┘
                                              │
                                              ▼
             ┌─────────────────────────────────────────────────────────────────┐
             │     Multi-Shape Geometry & OLED AOD Engine (`core/layout.py`)   │
             │  • Bezel-safe scaling for Round, Rect, Square & Pill screens    │
             │  • Seamless edge-bleed / soft-ambient backdrop continuation     │
             │  • Low-OPR (<16%) burn-in-safe AOD & Night Lume OLED synthesis  │
             └────────────────────────────────┬────────────────────────────────┘
                                              │
          ┌───────────────────────────────────┴───────────────────────────────────┐
          ▼                                   ▼                                   ▼
   Direct Binaries (25 profiles)       Project Bundles (25 profiles)      Universal Outputs
   • miwtool-bin   (.bin)              • easyface-fprj (.fprj.zip)        • web-standalone (.html)
   • zepp-zpk      (.zpk)              • wear-os-wff   (.wff.zip)         • asteroidos (.asteroid.zip)
   • huawei-hwt    (.hwt)              • garmin-ciq    (.garmin.zip)
   • watchmaker    (.watch)            • pebble-pbw    (.pebble.zip)
   • clockology    (.clock)
   • banglejs      (.bangle.zip)
```

## 2. Core Subsystems

### 2.1 Pure-Python Binary Ingestion (`klokfaces/ingest/miwtool_bin.py`)
- Decodes any Xiaomi Vela v1 `.bin` (`0x5A 0xA5 0x34 0x12`) directly into `KlokFaceIR` using vectorized NumPy RGB565 + 8-bit alpha decoding (`~16 ms` per binary).
- Handles signed `int16` two's-complement coordinates/pivots, `ot3` shared digit tables, `values_ranges` upper-bound tables, and `RMSS` rotational masks.
- Strips Redmi Watch 2 Lite dummy `ot3` firmware anchor patches automatically.

### 2.2 Face-First Procedural Pipeline (`klokfaces/core/catalog.py` & `layout.py`)
- **Procedural-First Resolution**: When a new watchface is registered in `PROCEDURAL_ADAPTERS` and `CURATED_FACES` without a prebuilt `.bin`, `available_languages_for_face()` and `load_face_ir()` synthesize its `KlokFaceIR` directly so all 12 exporters work immediately on Day 1.
- **Procedural Fast-Path (`PROCEDURAL_ADAPTERS`)**: Flagship geometric faces (`minimal_60`, `azure_sweep`, `ultratr`, `diver_light`, `diver_indigo`, `riviera_maritime`, `desk_analog`, `desk_lcd`, `silk_ribbon`, the 15-edition Monochrome Dark Calendar collection including `calendar_daily`, plus the 29-edition Bauhaus Clock collection — 14 Daytime dials led by `bauhaus_mint` + 15 pure-black Night Lume editions led by `bauhaus_lume_lavender` including hourly color-shifting `bauhaus_hourly_light`/`bauhaus_hourly_dark`) project all ticks, numerals, 3D applied batons, ceramic bezels, and sculpted hands natively at 4× supersampling onto any target shape (`round`, `rect`, `pill`) with balanced rectangular corners and full-bleed circular geometry.
- **Universal Bezel-Safe Transformer**: Computes inscribed radial clearance on circular bezels, centered straight-wall placement on pill bands (`192×490`, `212×520`, `194×368`), and corner-arc clearance on rectangular displays with seamless full-bleed backdrops.
- **OLED Burn-in Protection**: Synthesizes dedicated AOD scenes omitting 1-Hz second widgets, keeping On-Pixel Ratio (OPR) under `16%` (and `< 4.5%` on Bauhaus Night Lume).

### 2.3 Twelve Store-Free Exporters (`klokfaces/exporters/`)
1. **`miwtool_bin.py`** (`.bin`): Fast-path copy for prebuilt binaries + direct `KlokFaceIR -> .bin` compilation via `miwtool` (auto-injecting the required `ot3` firmware anchor) for Redmi Watch 2 Lite / Watch 2 / POCO Watch.
2. **`zepp_zpk.py`** (`.zpk` & `device.zip`): Pure-Python Zepp OS v3 compiler covering 8 round/rect/pill profiles (incl. Amazfit Band 7 & Xiaomi Smart Band 7).
3. **`huawei_hwt.py`** (`.hwt`): Standard Huawei/Honor theme package with `description.xml`, `preview/cover.jpg`, `icon_small.jpg`, and nested `com.huawei.watchface` ZIP (`watch_face_info.xml`, `watch_face_config.xml`, `res/`, `aod/`).
4. **`easyface_fprj.py`** (`.fprj.zip`): `ooflet/Mi-Create` XML project generator (Active + `AOD/`) covering 13 HyperOS/Vela Gen2 Xiaomi watches & bands.
5. **`wear_os_wff.py`** (`.wff.zip`): Codeless Android Watch Face Format (`android:hasCode="false"`) bundle for round (`450×450`) and rect (`402×476`) Wear OS watches with local self-signing `build_apk.sh`.
6. **`watchmaker.py`** (`.watch`): Centered-coordinate WatchMaker archive with symmetrically center-padded analog hands, unlocking legacy Samsung Tizen (Galaxy Watch 1–3, Active 1–2, Gear S3) + zero-ADB Wear OS / iOS WatchMaker.
7. **`clockology.py`** (`.clock`): Unencrypted ZIP-plist generator for zero-account Apple Watch importing (Series 4–10, SE, Ultra 1–2).
8. **`garmin_ciq.py`** (`.garmin.zip`): Connect IQ Monkey C project with AngelCode `.fnt` custom bitmap fonts and `build_prg.sh` covering 7 AMOLED & MIP profiles (`240²`..`454²` + `320×360` rect).
9. **`pebble_pbw.py`** (`.pebble.zip`): Pebble SDK 4 C project with exact 64-color RGB222 quantization (`{0, 85, 170, 255}`), `package.json`, `wscript`, `src/c/main.c`, and `build_pbw.sh` for Pebble/Core Devices (`basalt`, `aplite`, `diorite`, `chalk`, `emery`).
10. **`banglejs.py`** (`.bangle.zip`): Espruino WebBluetooth app bundle (`.app.js`, `.info`, `.img`) for Bangle.js 1 & 2.
11. **`asteroidos.py`** (`.asteroid.zip`): Zero-compile QtQuick 2.9 QML watchface bundle + `install_adb.sh` for open-source Linux smartwatches.
12. **`web_standalone.py`** (`.html`): Single-file offline HTML5 Canvas watchface embedding Active + OLED AOD dials, analog hands, and digit strips as base64 data URIs with live 60fps hands and interactive bezel/AOD/fullscreen toggles.

### 2.4 CLI, Doctor & Mockup Pipeline
- `python3 -m klokfaces doctor` checks exporter coverage, target registry integrity, catalog/preview parity (`95` faces, `151` EN/TR binaries, `95/95/95` round/rect/pill previews), and local/optional SDKs.
- `python3 -m klokfaces build --target all|direct|project|ecosystems|exporter:<name>|<ids>` drives parallel batch compilation (`7,550` packages across `50` profiles / `12` ecosystems).
- `scripts/build_device_mockups.py` composites pure text-free real-watch hardware mockups, Bauhaus palette grids, dynamic color-shifting sheets, and the animated GIF showcase under `docs/images/`.

## 3. Closed Ecosystems & Security Hygiene
- Closed ecosystems without third-party watchface SDKs or sideloading (Coros, Polar proprietary OS, Suunto, Whoop, Fitbit Sense 2 / Versa 4) cannot be targeted without vendor support.
- Never commit Xiaomi BLE auth keys (`REDMI_WATCH_AUTH_KEY`), Android keystores, or Garmin RSA `.pem`/`.der` keys (excluded in `.gitignore`).
