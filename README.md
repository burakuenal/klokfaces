<h1 align="center">KlokFaces</h1>

<p align="center">
  <i>A store-free watchface studio built for 12 smartwatch ecosystems and 166+ models</i>
</p>

<p align="center">
  <a href="https://github.com/burakuenal/klokfaces/actions/workflows/ci.yml"><img src="https://github.com/burakuenal/klokfaces/actions/workflows/ci.yml/badge.svg" alt="CI" height="28" /></a>
  <img src="docs/images/badges/python.svg" alt="Python 3.12+" height="28" />
  <img src="docs/images/badges/watchfaces.svg" alt="95 Curated Watchfaces" height="28" />
  <img src="docs/images/badges/ecosystems.svg" alt="12 Store-Free Ecosystems" height="28" />
  <br />
  <img src="docs/images/badges/targets.svg" alt="50 Profiles / 166 Models" height="28" />
  <img src="docs/images/badges/packages.svg" alt="7,550 Built Packages" height="28" />
  <img src="docs/images/badges/distribution.svg" alt="15 Built-in Languages" height="28" />
</p>

Klokfaces is an open multi-smartwatch watchface studio and cross-compiler built around a unified layer intermediate representation (`KlokFaceIR`). It transforms **95 curated watchfaces** (**151 localized English & Turkish variants**) into native packages for **50 device profiles across 12 ecosystems** — from Xiaomi, Amazfit, Huawei, Wear OS, Apple Watch, and Garmin down to Pebble, Bangle.js, AsteroidOS, and standalone web clocks.

Every target installs directly onto hardware through local Bluetooth, Wi-Fi QR scan, Gadgetbridge, Wireless ADB, Clockology / WatchMaker import, USB Mass Storage, WebBluetooth, or any modern browser.

## Features

- **Direct local installation:** Self-contained watchface packages install straight onto hardware over Bluetooth, Wi-Fi QR, ADB, USB, or browser.
- **Interactive terminal creator & custom text:** Run `python -m klokfaces` with zero arguments to pick your watch, face, **15 built-in languages** (`EN, TR, DE, FR, ES, IT, PT, NL, PL, RU, EL, JA, KO, ZH, AR`), or enter custom headers, weekdays, month names, weather labels, and year across all **56 text-bearing watchfaces** — with automatic script-aware font selection and built-in Arabic RTL shaping.
- **Unified multi-shape geometry engine:** 4× supersampled procedural rendering adapts `round`, `rect`, and narrow `pill` screens edge-to-edge — including full-height stretched layouts like **Riviera Maritime** on Xiaomi Smart Band 10 / 9 / 8.
- **Burn-in-safe OLED Always-On Display:** Automatically synthesizes low-OPR (`< 16%`) AOD variants for AMOLED watches while keeping active dials crisp and full-bleed.
- **Structured watchface families:** Organized cleanly into **9 dedicated collections** — Bauhaus Daytime (14), Bauhaus Night Lume (15), Drum Daytime (14), Drum Dark (16), Monochrome Dark Calendar (15), Industrial Clocks (2), Classic & Luxury (4), 3D Companions (8), and Minimal & Retro Utility (7).
- **Selective live animations:** Ships 9 purpose-built animated watchfaces across the **8 ecosystems with smooth graphics engines**, while keeping **4 low-power / e-paper / BLE-flash ecosystems** crisp and static for battery life.
- **Dynamic hourly & daily color-shifting:** `bauhaus_hourly_dark`, `bauhaus_hourly_light`, `drum_hourly_dark`, `drum_hourly_light`, and `calendar_daily` cycle automatically once per hour or once per day across **all 12 ecosystems**.
- **Pre-built output parity:** Generates **7,550 verified packages** (151 EN/TR variants × 50 profiles) with `0` missing files.

## Supported Devices

Organized into **4 platform families** covering all **12 store-free ecosystems**, **50 active target profiles**, and **166+ compatible models**.

### Xiaomi & Redmi — HyperOS & Vela

<sub><b>14 profiles · 23 models</b> · Direct BLE <code>.bin</code> (<code>miwtool-bin</code>) &amp; EasyFace <code>.fprj.zip</code> (<code>easyface-fprj</code>)</sub>

<table align="center">
  <tr>
    <td align="center" width="25%">
      <img src="docs/images/devices/redmi_watch_5.png" alt="Redmi Watch 5" width="180" /><br />
      <b>Redmi Watch 5</b><br />
      <sub>432×514 Rect · <code>easyface-fprj</code></sub><br />
      <sub><i>Bauhaus Mint</i></sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/xiaomi_watch_s4.png" alt="Xiaomi Watch S4" width="180" /><br />
      <b>Xiaomi Watch S4</b><br />
      <sub>466×466 Round · <code>easyface-fprj</code></sub><br />
      <sub><i>Royal Diver Light</i></sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/xiaomi_band_10.png" alt="Xiaomi Smart Band 10" width="180" /><br />
      <b>Xiaomi Smart Band 10</b><br />
      <sub>212×520 Pill · <code>easyface-fprj</code></sub><br />
      <sub><i>Riviera Maritime</i></sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/redmi_watch_2_lite.png" alt="Redmi Watch 2 Lite" width="180" /><br />
      <b>Redmi Watch 2 Lite</b><br />
      <sub>320×360 Rect · <code>miwtool-bin</code></sub><br />
      <sub><i>Bauhaus White</i></sub>
    </td>
  </tr>
</table>

### Amazfit & Huawei — Zepp OS & HarmonyOS

<sub><b>13 profiles · 49 models</b> · Direct Binary <code>.zpk</code> (<code>zepp-zpk</code>) &amp; <code>.hwt</code> (<code>huawei-hwt</code>)</sub>

<table align="center">
  <tr>
    <td align="center" width="25%">
      <img src="docs/images/devices/amazfit_balance.png" alt="Amazfit Balance" width="180" /><br />
      <b>Amazfit Balance</b><br />
      <sub>480×480 Round · <code>zepp-zpk</code></sub><br />
      <sub><i>Bauhaus Lume Lavender</i></sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/amazfit_gts4.png" alt="Amazfit GTS 4" width="180" /><br />
      <b>Amazfit GTS 4</b><br />
      <sub>390×450 Rect · <code>zepp-zpk</code></sub><br />
      <sub><i>Calendar Daily (TR)</i></sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/huawei_watch_gt5_pro.png" alt="Huawei Watch GT 5 Pro" width="180" /><br />
      <b>Huawei Watch GT 5 Pro</b><br />
      <sub>466×466 Round · <code>huawei-hwt</code></sub><br />
      <sub><i>Royal Diver Indigo</i></sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/huawei_watch_fit_3.png" alt="Huawei Watch Fit 3" width="180" /><br />
      <b>Huawei Watch Fit 3</b><br />
      <sub>408×480 Rect · <code>huawei-hwt</code></sub><br />
      <sub><i>Cozy Plush (Live)</i></sub>
    </td>
  </tr>
</table>

### Wear OS, Apple Watch, Garmin & Tizen

<sub><b>14 profiles · 68 models</b> · <code>.wff.zip</code> (<code>wear-os-wff</code>), <code>.clock</code> (<code>clockology</code>), <code>.garmin.zip</code> (<code>garmin-ciq</code>) &amp; <code>.watch</code> (<code>watchmaker</code>)</sub>

<table align="center">
  <tr>
    <td align="center" width="25%">
      <img src="docs/images/devices/wear_os_galaxy_watch.png" alt="Galaxy Watch 7 / Pixel Watch" width="180" /><br />
      <b>Galaxy Watch 7 / Pixel</b><br />
      <sub>450×450 Round · <code>wear-os-wff</code></sub><br />
      <sub><i>Octopus 3D (Live)</i></sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/apple_watch_ultra_2.png" alt="Apple Watch Ultra 2" width="180" /><br />
      <b>Apple Watch Ultra 2</b><br />
      <sub>410×502 Rect · <code>clockology</code></sub><br />
      <sub><i>Ultra Digital (60fps)</i></sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/garmin_fenix_8.png" alt="Garmin Fenix 8" width="180" /><br />
      <b>Garmin Fenix 8</b><br />
      <sub>454×454 Round · <code>garmin-ciq</code></sub><br />
      <sub><i>Bauhaus Hourly Dark</i></sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/watchmaker_galaxy_watch_3.png" alt="Galaxy Watch 3 / Gear S3" width="180" /><br />
      <b>Galaxy Watch 3 / Gear S3</b><br />
      <sub>512×512 Round · <code>watchmaker</code></sub><br />
      <sub><i>Silk Ribbon (Live)</i></sub>
    </td>
  </tr>
</table>

### Open-Source, E-Paper & Universal Web

<sub><b>9 profiles · 26 models</b> · <code>.pebble.zip</code> (<code>pebble-pbw</code>), <code>.bangle.zip</code> (<code>banglejs</code>), <code>.asteroid.zip</code> (<code>asteroidos</code>) &amp; <code>.html</code> (<code>web-standalone</code>)</sub>

<table align="center">
  <tr>
    <td align="center" width="25%">
      <img src="docs/images/devices/pebble_time.png" alt="Pebble Time / Core 2" width="180" /><br />
      <b>Pebble Time / Core 2</b><br />
      <sub>144×168 Rect · <code>pebble-pbw</code></sub><br />
      <sub><i>Drum Crimson</i></sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/banglejs_2.png" alt="Bangle.js 2" width="180" /><br />
      <b>Bangle.js 2</b><br />
      <sub>176×176 Square · <code>banglejs</code></sub><br />
      <sub><i>Bauhaus Noir</i></sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/asteroidos_round.png" alt="AsteroidOS Round" width="180" /><br />
      <b>AsteroidOS Round</b><br />
      <sub>400×400 Round · <code>asteroidos</code></sub><br />
      <sub><i>Unicorn 3D (Live)</i></sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/web_standby.png" alt="Web / StandBy Clock" width="180" /><br />
      <b>Web / StandBy Clock</b><br />
      <sub>480×480 Round · <code>web-standalone</code></sub><br />
      <sub><i>Azure Sweep (60fps)</i></sub>
    </td>
  </tr>
</table>

<details>
<summary><b>View all 50 active target profiles by platform family (166+ compatible models)</b></summary>

#### Xiaomi & Redmi (14 profiles · 23 models)

| Target ID | Compatible Models | Shape | Resolution | Exporter | Format | Models |
|---|---|---|---|---|---|---:|
| `xiaomi-redmi-watch-2-lite` | Redmi Watch 2 Lite / Watch 2 / POCO Watch | `rect` | `320×360` | `miwtool-bin` | `.bin` | 3 |
| `xiaomi-redmi-watch-5` | Redmi Watch 5 | `rect` | `432×514` | `easyface-fprj` | `.fprj.zip` | 1 |
| `xiaomi-redmi-watch-5-lite` | Redmi Watch 5 Lite | `rect` | `410×502` | `easyface-fprj` | `.fprj.zip` | 1 |
| `xiaomi-redmi-watch-5-active` | Redmi Watch 5 Active | `rect` | `320×385` | `easyface-fprj` | `.fprj.zip` | 1 |
| `xiaomi-redmi-watch-4` | Redmi Watch 4 | `rect` | `390×450` | `easyface-fprj` | `.fprj.zip` | 1 |
| `xiaomi-redmi-watch-3` | Redmi Watch 3 | `rect` | `390×450` | `easyface-fprj` | `.fprj.zip` | 1 |
| `xiaomi-redmi-watch-3-active` | Redmi Watch 3 Active | `rect` | `240×280` | `easyface-fprj` | `.fprj.zip` | 2 |
| `xiaomi-watch-s3-s4` | Xiaomi Watch S3 / Watch S4 | `round` | `466×466` | `easyface-fprj` | `.fprj.zip` | 2 |
| `xiaomi-watch-s1-s2` | Xiaomi Watch S1 / S1 Active / S2 / Color 2 | `round` | `466×466` | `easyface-fprj` | `.fprj.zip` | 4 |
| `xiaomi-watch-s1-pro` | Xiaomi Watch S1 Pro | `round` | `480×480` | `easyface-fprj` | `.fprj.zip` | 1 |
| `xiaomi-band-10` | Xiaomi Smart Band 10 | `pill` | `212×520` | `easyface-fprj` | `.fprj.zip` | 1 |
| `xiaomi-band-8-9` | Xiaomi Smart Band 8 / Smart Band 9 | `pill` | `192×490` | `easyface-fprj` | `.fprj.zip` | 2 |
| `xiaomi-band-8-9-pro` | Xiaomi Smart Band 8 Pro / 9 Pro | `rect` | `336×480` | `easyface-fprj` | `.fprj.zip` | 2 |
| `xiaomi-band-7-pro` | Xiaomi Smart Band 7 Pro | `rect` | `280×456` | `easyface-fprj` | `.fprj.zip` | 1 |

#### Amazfit & Huawei (13 profiles · 49 models)

| Target ID | Compatible Models | Shape | Resolution | Exporter | Format | Models |
|---|---|---|---|---|---|---:|
| `amazfit-round-480` | Amazfit Balance / T-Rex 3 | `round` | `480×480` | `zepp-zpk` | `.zpk` | 3 |
| `amazfit-round-466` | Amazfit GTR 4 / Cheetah / Active 2 | `round` | `466×466` | `zepp-zpk` | `.zpk` | 5 |
| `amazfit-round-454` | Amazfit GTR 3 / GTR 3 Pro / T-Rex 2 / Ultra | `round` | `454×454` | `zepp-zpk` | `.zpk` | 5 |
| `amazfit-rect-390x450` | Amazfit GTS 4 / GTS 3 / Active / Cheetah Sq | `rect` | `390×450` | `zepp-zpk` | `.zpk` | 5 |
| `amazfit-rect-336x384` | Amazfit GTS 4 Mini | `rect` | `336×384` | `zepp-zpk` | `.zpk` | 1 |
| `amazfit-rect-320x380` | Amazfit Bip 5 / Bip 5 Unity | `rect` | `320×380` | `zepp-zpk` | `.zpk` | 2 |
| `amazfit-band-7` | Amazfit Band 7 | `pill` | `194×368` | `zepp-zpk` | `.zpk` | 1 |
| `xiaomi-band-7-zepp` | Xiaomi Smart Band 7 (Zepp OS 1.0) | `pill` | `192×490` | `zepp-zpk` | `.zpk` | 2 |
| `huawei-round-466` | Huawei Watch GT 5 / GT 4 / GT 3 / Watch 4 / Ultimate / Honor GS 3–4 | `round` | `466×466` | `huawei-hwt` | `.hwt` | 9 |
| `huawei-round-454` | Huawei Watch GT 2 / GT 2 Pro / GT 2e / Honor MagicWatch 2 | `round` | `454×454` | `huawei-hwt` | `.hwt` | 5 |
| `huawei-fit-408x480` | Huawei Watch Fit 3 / Fit 4 / Fit 4 Pro | `rect` | `408×480` | `huawei-hwt` | `.hwt` | 3 |
| `huawei-fit-336x480` | Huawei Watch Fit 2 / Fit SE / Fit New | `rect` | `336×480` | `huawei-hwt` | `.hwt` | 3 |
| `huawei-band-194x368` | Huawei Band 10 / 9 / 8 / 7 / Honor Band 9 | `rect` | `194×368` | `huawei-hwt` | `.hwt` | 5 |

#### Wear OS, Apple Watch, Garmin & Tizen (14 profiles · 68 models)

| Target ID | Compatible Models | Shape | Resolution | Exporter | Format | Models |
|---|---|---|---|---|---|---:|
| `wear-os-wff-450` | Galaxy Watch 4–7 & Ultra / Pixel Watch 1–3 / OnePlus Watch 2–3 | `round` | `450×450` | `wear-os-wff` | `.wff.zip` | 12 |
| `wear-os-wff-rect-402x476` | Oppo Watch 1–4 / Square Wear OS | `rect` | `402×476` | `wear-os-wff` | `.wff.zip` | 4 |
| `apple-watch-clockology-416x496` | Apple Watch Series 7 / 8 / 9 / 10 & SE (41–46mm) | `rect` | `416×496` | `clockology` | `.clock` | 5 |
| `apple-watch-clockology-410x502` | Apple Watch Ultra / Ultra 2 (49mm) | `rect` | `410×502` | `clockology` | `.clock` | 2 |
| `apple-watch-clockology-368x448` | Apple Watch SE (40/44mm) & Series 4–6 | `rect` | `368×448` | `clockology` | `.clock` | 4 |
| `garmin-ciq-454` | Garmin Venu 3 / Forerunner 965 / Fenix 8 47–51mm / Epix Pro | `round` | `454×454` | `garmin-ciq` | `.garmin.zip` | 5 |
| `garmin-ciq-416` | Garmin Forerunner 265 / Venu 2 / Fenix 8 43mm / Epix Gen 2 | `round` | `416×416` | `garmin-ciq` | `.garmin.zip` | 5 |
| `garmin-ciq-390` | Garmin Venu 3S / Vivoactive 5–6 / FR 165 / 265S | `round` | `390×390` | `garmin-ciq` | `.garmin.zip` | 7 |
| `garmin-ciq-rect-320x360` | Garmin Venu Sq 2 / Venu Sq 2 Music | `rect` | `320×360` | `garmin-ciq` | `.garmin.zip` | 2 |
| `garmin-ciq-280` | Garmin Fenix 7X / 8 Solar 51mm / Enduro 2–3 / Tactix 7 (MIP) | `round` | `280×280` | `garmin-ciq` | `.garmin.zip` | 5 |
| `garmin-ciq-260` | Garmin Fenix 7 / Forerunner 255 / 955 (MIP) | `round` | `260×260` | `garmin-ciq` | `.garmin.zip` | 4 |
| `garmin-ciq-240` | Garmin Forerunner 55 / 245 / 945 / Fenix 7S / Vivoactive 4S (MIP) | `round` | `240×240` | `garmin-ciq` | `.garmin.zip` | 5 |
| `watchmaker-round-512` | Galaxy Watch 1–3 / Active 1–2 / Gear S3 + No-ADB Wear OS | `round` | `512×512` | `watchmaker` | `.watch` | 6 |
| `watchmaker-rect-416x496` | Universal Square/Rect Wear OS & iOS WatchMaker | `rect` | `416×496` | `watchmaker` | `.watch` | 2 |

#### Open-Source, E-Paper & Universal Web (9 profiles · 26 models)

| Target ID | Compatible Models | Shape | Resolution | Exporter | Format | Models |
|---|---|---|---|---|---|---:|
| `pebble-time-144x168` | Pebble Time / Time Steel / Pebble 2 / Core 2 Duo | `rect` | `144×168` | `pebble-pbw` | `.pebble.zip` | 5 |
| `pebble-round-180` | Pebble Time Round | `round` | `180×180` | `pebble-pbw` | `.pebble.zip` | 1 |
| `pebble-time-2-200x228` | Pebble Time 2 / Core Time 2 | `rect` | `200×228` | `pebble-pbw` | `.pebble.zip` | 2 |
| `banglejs-2` | Bangle.js 2 (Reflective 3-bit Color) | `rect` | `176×176` | `banglejs` | `.bangle.zip` | 1 |
| `banglejs-1` | Bangle.js 1 | `rect` | `240×240` | `banglejs` | `.bangle.zip` | 1 |
| `asteroidos-round-400` | AsteroidOS Round (Fossil Gen 4–6, Huawei W1, TicWatch, LG) | `round` | `400×400` | `asteroidos` | `.asteroid.zip` | 5 |
| `asteroidos-square-320` | AsteroidOS Square (ZenWatch, SW3, Polar M600, LG G Watch) | `rect` | `320×320` | `asteroidos` | `.asteroid.zip` | 4 |
| `web-round-480` | Universal Interactive Web / StandBy / Desktop Clock (Round) | `round` | `480×480` | `web-standalone` | `.html` | 4 |
| `web-rect-390x450` | Universal Interactive Web / StandBy / Desktop Clock (Rect) | `rect` | `390×450` | `web-standalone` | `.html` | 3 |

</details>

## Watchface Collections

Every watchface belongs to a dedicated visual collection (**95 curated editions total**):

| # | Collection | Count | Highlights |
|---:|---|---:|---|
| 1 | **Bauhaus Daytime** | 14 | 13 solid daytime ceramic dials led by **Bauhaus Mint** + `bauhaus_hourly_light` |
| 2 | **Bauhaus Night Lume** | 15 | 14 pure-black OLED Super-LumiNova dials led by **Bauhaus Lume Lavender** + `bauhaus_hourly_dark` |
| 3 | **Drum Daytime** | 14 | 5-row geometric calendar drums (`SAAT`/`TIME`, `DD.MM`, `HH:MM`, 4-letter weekday, year) in 13 Daytime palettes + `drum_hourly_light` (EN & TR) |
| 4 | **Drum Dark** | 16 | Pure-black OLED 5-row calendar drums led by **Drum Crimson** & **Drum Gold**, 13 luminous dark bands + `drum_hourly_dark` (EN & TR) |
| 5 | **Monochrome Dark Calendar** | 15 | 14 single-color OLED calendars matching the Night Lume palette + `calendar_daily` (EN & TR) |
| 6 | **Industrial Clocks** | 2 | Warm putty-stone recessed **Industrial Clock 1** (analog) & **Industrial Digital 1** (3-row 7-segment LCD) |
| 7 | **Classic & Luxury** | 4 | Royal Diver ceramic divers, Riviera Maritime (full-height on bands), Clipper Classic |
| 8 | **3D Companions & Character Faces** | 8 | Silk Ribbon, Octopus 3D, Cozy Plush, Unicorn 3D, Terracotta Loop, Sunny Prism, Orb Bot, Polka Character |
| 9 | **Minimal, Sport & Retro Utility** | 7 | Minimal 60, Numerals Duo, Azure Sweep, Ultra Digital, Activity Analog, Utility, Retro Film 200 |
| | **Total** | **95** | **151 localized EN/TR variants · 7,550 built packages across 50 profiles** |

### 1. Bauhaus Daytime (14 Editions)

Led by **Bauhaus Mint**, featuring 13 solid daytime dials plus the hourly cycling `bauhaus_hourly_light` edition:

![Bauhaus daytime colored collection led by Mint](docs/images/bauhaus_colored.png)

<sub><b>Row 1:</b> <b>Bauhaus Mint</b> · Bauhaus White · Bauhaus Mist · Bauhaus Navy · Bauhaus Green · Bauhaus Cyan · Bauhaus Peach</sub><br />
<sub><b>Row 2:</b> Bauhaus Yellow · Bauhaus Cream · Bauhaus Sage · Bauhaus Lavender · Bauhaus Slate · Bauhaus Noir · Bauhaus Hourly Light</sub>

### 2. Bauhaus Night Lume (15 Editions)

Led by **Bauhaus Lume Lavender**, featuring 14 pure-black OLED Night Lume dials plus the hourly cycling `bauhaus_hourly_dark` edition:

![Bauhaus night lume dark collection led by Lavender](docs/images/bauhaus_dark_lume.png)

<sub><b>Row 1:</b> <b>Bauhaus Lume Lavender</b> · Lume Cyan · Lume Red · Lume Orange · Lume Pink</sub><br />
<sub><b>Row 2:</b> Lume Seafoam · Lume Sky · Lume Amber · Lume Green · Lume Aqua</sub><br />
<sub><b>Row 3:</b> Lume Yellow · Lume Lime · Lume Ice · Lume White · Bauhaus Hourly Dark</sub>

### 3. Drum Daytime (14 Editions)

5-row geometric block calendar drums (`SAAT`/`TIME`, live `DD.MM`, flat colored center band `HH:MM`, 4-letter localized weekday `PAZR..CMRT` / `SUND..SATU`, and peeking year) in all 13 studio daytime palettes plus `drum_hourly_light` (EN & TR):

<table align="center">
  <tr>
    <td align="center" width="25%">
      <img src="docs/images/devices/drum_day_mint.png" alt="Drum Day Mint Rect" width="180" /><br />
      <b>Drum Day Mint</b><br />
      <sub><code>drum_day_mint</code> · Rect</sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/drum_day_mint_round.png" alt="Drum Day Mint Round" width="180" /><br />
      <b>Drum Day Mint</b><br />
      <sub><code>drum_day_mint</code> · Round</sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/drum_day_white.png" alt="Drum Day White Rect" width="180" /><br />
      <b>Drum Day White</b><br />
      <sub><code>drum_day_white</code> · Rect</sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/drum_day_navy_round.png" alt="Drum Day Navy Round" width="180" /><br />
      <b>Drum Day Navy</b><br />
      <sub><code>drum_day_navy</code> · Round</sub>
    </td>
  </tr>
</table>

![Drum daytime colored collection led by Mint](docs/images/drum_daytime.png)

<sub><b>Row 1:</b> <b>Drum Day Mint</b> · Day White · Day Mist · Day Navy · Day Green · Day Cyan · Day Peach</sub><br />
<sub><b>Row 2:</b> Day Yellow · Day Cream · Day Sage · Day Lavender · Day Slate · Day Noir · Drum Hourly Light</sub>

### 4. Drum Dark (16 Editions)

Pure-black OLED 5-row geometric calendar drums featuring the upgraded **Drum Crimson** and **Drum Gold**, all 13 Night Lume band editions with auto-contrast numerals, plus `drum_hourly_dark` (EN & TR):

<table align="center">
  <tr>
    <td align="center" width="25%">
      <img src="docs/images/devices/drum_crimson.png" alt="Drum Crimson Rect" width="180" /><br />
      <b>Drum Crimson</b><br />
      <sub><code>drum_crimson</code> · Rect</sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/drum_crimson_round.png" alt="Drum Crimson Round" width="180" /><br />
      <b>Drum Crimson</b><br />
      <sub><code>drum_crimson</code> · Round</sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/drum_gold.png" alt="Drum Gold Rect" width="180" /><br />
      <b>Drum Gold</b><br />
      <sub><code>drum_gold</code> · Rect</sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/drum_gold_round.png" alt="Drum Gold Round" width="180" /><br />
      <b>Drum Gold</b><br />
      <sub><code>drum_gold</code> · Round</sub>
    </td>
  </tr>
</table>

![Drum dark OLED collection led by Crimson and Gold](docs/images/drum_dark.png)

<sub><b>Row 1:</b> <b>Drum Crimson</b> · <b>Drum Gold</b> · Drum Orange · Drum Lavender</sub><br />
<sub><b>Row 2:</b> Drum Pink · Drum Seafoam · Drum Sky · Drum Cyan</sub><br />
<sub><b>Row 3:</b> Drum Amber · Drum Green · Drum Aqua · Drum Yellow</sub><br />
<sub><b>Row 4:</b> Drum Lime · Drum Ice · Drum White · Drum Hourly Dark</sub>

### 5. Monochrome Dark Calendar (15 Editions)

Pure-black OLED monthly calendars strictly in single-color Night Lume hues, plus the daily auto-shifting `calendar_daily` edition (EN & TR):

![Monochrome dark calendar collection with 15 single-color editions](docs/images/collection_calendars.png)

<sub><b>Row 1:</b> Calendar Red · Calendar Orange · Calendar Lavender · Calendar Pink · Calendar Seafoam</sub><br />
<sub><b>Row 2:</b> Calendar Sky · Calendar Cyan · Calendar Amber · Calendar Green · Calendar Aqua</sub><br />
<sub><b>Row 3:</b> Calendar Yellow · Calendar Lime · Calendar Ice · Calendar White · <b>Calendar Daily</b></sub>

### 6. Industrial Clocks (2 Editions)

Warm putty-stone (`#DFDED8` / `#C5C8C1`) recessed matte shells with Signal Orange tactile accents, live analog hands (`desk_analog`) and 3-row chamfered 7-segment LCD digits (`desk_lcd`), natively built for `rect`, `round`, `pill`, and `< 3%` OPR OLED AOD:

<table align="center">
  <tr>
    <td align="center" width="25%">
      <img src="docs/images/devices/industrial_clock_1.png" alt="Industrial Clock 1 Rect" width="180" /><br />
      <b>Industrial Clock 1</b><br />
      <sub><code>desk_analog</code> · Rect</sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/industrial_clock_1_round.png" alt="Industrial Clock 1 Round" width="180" /><br />
      <b>Industrial Clock 1</b><br />
      <sub><code>desk_analog</code> · Round</sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/industrial_digital_1.png" alt="Industrial Digital 1 Rect" width="180" /><br />
      <b>Industrial Digital 1</b><br />
      <sub><code>desk_lcd</code> · Rect</sub>
    </td>
    <td align="center" width="25%">
      <img src="docs/images/devices/industrial_digital_1_round.png" alt="Industrial Digital 1 Round" width="180" /><br />
      <b>Industrial Digital 1</b><br />
      <sub><code>desk_lcd</code> · Round</sub>
    </td>
  </tr>
</table>

### 7. Classic & Luxury (4 Editions)

Ceramic divers, nautical depth bands, and porcelain classic numerals:

![Classic and luxury watchface collection](docs/images/collection_classic_luxury.png)

<sub><b>Left to Right:</b> Royal Diver Light · Royal Diver Indigo · Riviera Maritime · Clipper Classic</sub>

### 8. 3D Companions & Character Faces (8 Editions)

Full-bleed 3D characters, tactile companions, and the Silk Ribbon backdrop:

![3D companions and character watchface collection](docs/images/collection_companions.png)

<sub><b>Row 1:</b> Silk Ribbon · Octopus 3D · Cozy Plush · Unicorn 3D</sub><br />
<sub><b>Row 2:</b> Terracotta Loop · Sunny Prism · Orb Bot · Polka Character</sub>

### 9. Minimal, Sport & Retro Utility (7 Editions)

Architectural minimalism, bold typographic blocks, 60fps perimeter sweeps, activity rings, field utility, and 35mm retro film LCD:

![Minimal, sport, and retro utility watchface collection](docs/images/collection_minimal_utility.png)

<sub><b>Left to Right:</b> Minimal 60 · Numerals Duo · Azure Sweep · Ultra Digital · Activity Analog · Utility · Retro Film 200</sub>

## Live Animated Watchfaces

Animation is enabled **only where it genuinely adds motion value** — 9 curated faces running on the **8 ecosystems with smooth graphics engines**, while **4 low-power / e-paper / BLE-flash ecosystems** stay crisp and static:

![Live animated grid of the 9 selected animated watchfaces](docs/images/animated_showcase.gif)

<sub><b>Row 1:</b> Silk Ribbon (Silk Wave) · Octopus 3D (Float &amp; Glow) · Cozy Plush (Breathe)</sub><br />
<sub><b>Row 2:</b> Unicorn 3D (Halo &amp; Glint) · Terracotta Loop (Organic Pulse) · Sunny Prism (Squash &amp; Stretch)</sub><br />
<sub><b>Row 3:</b> Orb Bot (Zero-G Tilt) · Azure Sweep (60fps Second Sweep) · Ultra Digital (60fps Minute Sweep)</sub>

| Mode | Ecosystems | Runtime Behavior |
|---|---|---|
| **Live Animated (8)** | `web-standalone`, `zepp-zpk`, `wear-os-wff`, `huawei-hwt`, `easyface-fprj`, `watchmaker`, `clockology`, `asteroidos` | Native `IMG_ANIM` (12fps), WFF `[SECOND_MILLISECOND]` & `<Sweep>`, Huawei `ANIMATION`, EasyFace `Index_Src="1811"`, WatchMaker `{dss}`, Clockology `fps: 12`, QtQuick `Timer`, and 60fps HTML5 Canvas |
| **Static Low-Power (4)** | `pebble-pbw`, `banglejs`, `garmin-ciq`, `miwtool-bin` | Zero per-second sprite loops; baked static dials, `MINUTE_UNIT` / `60000 ms` sleep on non-second faces, and unmodified prebuilt RW2L `.bin` fast-path copies |

## Dynamic Color-Shifting Editions

Five watchfaces shift automatically once per **hour** (`DataSource.HOUR`) or once per **day** (`DataSource.DAY`) across **all 12 ecosystems** with negligible battery impact:

![Dynamic hourly Bauhaus, hourly Drum, and daily monochrome calendar transitions](docs/images/dynamic_color_shifting.png)

<sub><b>Row 1:</b> <code>bauhaus_hourly_dark</code> — 12 Night Lume hues (<code>00:09</code>, <code>02:09</code>, <code>04:09</code>, <code>06:09</code>, <code>08:09</code>, <code>10:09</code>)</sub><br />
<sub><b>Row 2:</b> <code>bauhaus_hourly_light</code> — 12 Daytime hues (<code>00:09</code>, <code>02:09</code>, <code>04:09</code>, <code>06:09</code>, <code>08:09</code>, <code>10:09</code>)</sub><br />
<sub><b>Row 3:</b> <code>drum_hourly_dark</code> — 12 Night Lume Drum bands (<code>00:09</code>, <code>02:09</code>, <code>04:09</code>, <code>06:09</code>, <code>08:09</code>, <code>10:09</code>)</sub><br />
<sub><b>Row 4:</b> <code>drum_hourly_light</code> — 12 Daytime Drum shells &amp; bands (<code>00:09</code>, <code>02:09</code>, <code>04:09</code>, <code>06:09</code>, <code>08:09</code>, <code>10:09</code>)</sub><br />
<sub><b>Row 5:</b> <code>calendar_daily</code> — 14 Monochrome Dark hues (Day <code>01</code>, <code>03</code>, <code>05</code>, <code>07</code>, <code>09</code>, <code>11</code>)</sub>

## Ecosystem Support & Install Matrix

| Ecosystem / Exporter | Profiles | Built Pkgs | Format | Install Method |
|---|---:|---:|---|---|
| **Xiaomi HyperOS / Vela Gen2** (`easyface-fprj`) | 13 | 1,963 | `.fprj.zip` | **Project Bundle** — Local Mi Create / EasyFace compile → Gadgetbridge / Notify |
| **Amazfit / Zepp OS** (`zepp-zpk`) | 8 | 1,208 | `.zpk` | **Direct Binary** — Zepp Developer Mode QR (`klokfaces serve-zepp`) or Gadgetbridge |
| **Garmin Connect IQ** (`garmin-ciq`) | 7 | 1,057 | `.garmin.zip` | **Project Bundle** — Local RSA self-signed `.prg` → USB `/GARMIN/APPS/` |
| **Huawei / Honor** (`huawei-hwt`) | 5 | 755 | `.hwt` | **Direct Binary** — Gadgetbridge or Huawei/Honor theme manager |
| **Apple Watch** (`clockology`) | 3 | 453 | `.clock` | **Direct Binary** — Open on iPhone in the Clockology app |
| **PebbleOS / Core Devices** (`pebble-pbw`) | 3 | 453 | `.pebble.zip` | **Project Bundle** — Local `build_pbw.sh` → Rebble / Core / Gadgetbridge |
| **Wear OS 4 / 5 / 6** (`wear-os-wff`) | 2 | 302 | `.wff.zip` | **Project Bundle** — Self-signed codeless APK → `adb install` / Bugjaeger |
| **WatchMaker / Tizen** (`watchmaker`) | 2 | 302 | `.watch` | **Direct Binary** — Open directly in WatchMaker app |
| **Bangle.js** (`banglejs`) | 2 | 302 | `.bangle.zip` | **Direct Binary** — Chrome WebBluetooth (Espruino Web IDE) or Gadgetbridge |
| **AsteroidOS** (`asteroidos`) | 2 | 302 | `.asteroid.zip` | **Direct Binary** — `./install_adb.sh` (`adb push`) |
| **Universal Web / StandBy** (`web-standalone`) | 2 | 302 | `.html` | **Direct Binary** — Single-file offline HTML5 Canvas in any browser |
| **Xiaomi Vela v1** (`miwtool-bin`) | 1 | 151 | `.bin` | **Direct Binary** — Direct BLE (`klokfaces upload`), Gadgetbridge, or Notify |
| **Total** | **50** | **7,550** | **12 formats** | **Direct local install across all 12 ecosystems** |

> **Closed Ecosystems Note:** Brands without public third-party watchface SDKs or local sideloading (Coros, Polar proprietary OS, Suunto, Whoop, Fitbit Sense 2 / Versa 4) are intentionally excluded until open tooling exists.

## Interactive Terminal Creator (Any Language & Custom Text)

Launch the lightweight terminal creator (zero GUI, zero extra dependencies) to generate a watchface tailored to your exact watch, language preset, or custom words:

```bash
.venv/bin/python -m klokfaces
# or explicitly:
.venv/bin/python -m klokfaces create
```

It walks you through 4 quick prompts:
1. **Smartwatch:** Pick a platform family or search by model (`balance`, `ultra`, `band 10`, `fenix`…).
2. **Watchface:** Pick a collection or search by name (`crimson`, `mint`, `desk`…).
3. **Language / Custom Text** *(shown automatically for all **56 text-bearing watchfaces** — `Drum`, `Calendar`, `Utility`, `Ultra Digital`, `Silk Ribbon`, `Retro Film`, `ActAnalog`, and companion faces; the other 39 dials are language-free)*: Pick from **15 built-in languages** or enter your own custom header, 7 weekday labels (`Mon..Sun`), month name, 7 weather labels (`Clear..Foggy`), and year.
   - **Latin / European (9):** `en` English · `tr` Türkçe · `de` Deutsch · `fr` Français · `es` Español · `it` Italiano · `pt` Português · `nl` Nederlands · `pl` Polski
   - **Non-Latin & RTL (6):** `ru` Русский · `el` Ελληνικά · `ja` 日本語 · `ko` 한국어 · `zh` 中文 · `ar` العربية *(automatic cursive shaping & RTL ordering)*
   - **Automatic typography:** Full `A–Z`, Turkish/European diacritics (`Ç, Ğ, İ, Ö, Ş, Ü, Ä, É, Ñ, Ł, Ś…`), plus script-aware font selection (`Hiragino`, `Apple SD Gothic Neo`, `Geeza Pro` / `SF Arabic`, `Noto`, `Arial Unicode`) and built-in pure-Python Arabic shaping when `libraqm` is unavailable.
4. **Instant Output:** Generates the ready-to-install package + `mockup.png` (and AOD preview) under `dist/custom/` and prints the device's store-free install guide.

You can also pass locale/custom-text flags directly to `build`:

```bash
.venv/bin/python -m klokfaces build --face drum_crimson --target amazfit-round-466 --locale de
.venv/bin/python -m klokfaces build --face silk_ribbon --target amazfit-round-466 --locale ja
.venv/bin/python -m klokfaces build --face drum_day_mint --target xiaomi-redmi-watch-5 --locale custom --header KLOK --weekdays "MON,TUE,WED,THU,FRI,SAT,SUN" --year 2027
.venv/bin/python -m klokfaces build --face calendar_cyan --target amazfit-round-466 --locale fr --month 12
.venv/bin/python -m klokfaces build --face actanalog --target amazfit-round-466 --locale custom --weather "Sun,Fair,Cloud,Storm,Rain,Snow,Fog"
```

## Quick Start

```bash
# 1. Install editable CLI (or bootstrap isolated Python 3.12 virtualenv via ./scripts/bootstrap.sh)
pip install -e .
klokfaces doctor
# Or run via the virtualenv:
./scripts/bootstrap.sh
.venv/bin/python -m klokfaces doctor

# 3. Inspect all 95 watchfaces (151 EN/TR variants) and 50 store-free targets
.venv/bin/python -m klokfaces faces
.venv/bin/python -m klokfaces targets

# 4. Build for 12 flagship ecosystems, direct binaries, a single exporter, or ALL 50 targets
.venv/bin/python -m klokfaces build --face bauhaus_mint --target ecosystems --lang en
.venv/bin/python -m klokfaces build --face all --target direct --lang all
.venv/bin/python -m klokfaces build --face all --target exporter:banglejs --workers 8
.venv/bin/python -m klokfaces build --face all --target all --workers 8

# 5. Generate comparison sheet & regenerate text-free real-watch mockups
.venv/bin/python -m klokfaces sheet --face bauhaus_mint --lang en --all-ecosystems
PYTHONPATH=. .venv/bin/python scripts/build_device_mockups.py --chassis-dir /path/to/chassis

# 6. Instant QR sideload to Amazfit / Zepp OS, or direct BLE upload to Redmi Watch 2 Lite
.venv/bin/python -m klokfaces serve-zepp --file dist/packages/amazfit-round-466/bauhaus_lume_lavender_en/bauhaus_lume_lavender_en_amazfit-round-466.zpk
export REDMI_WATCH_AUTH_KEY="<32-char-hex-key>"
.venv/bin/python -m klokfaces upload --file faces/bauhaus_mint/bauhaus_mint.bin
```

## Authoring a New Watchface

1. Add a procedural adapter in `klokfaces/adapters/` decorated with `@register_procedural_adapter("my_face")`.
2. Register its `FaceCatalogEntry` inside `CURATED_FACES` in [`klokfaces/core/catalog.py`](klokfaces/core/catalog.py).
3. Run `.venv/bin/python -m klokfaces build --face my_face --target all` — all 12 exporters (including direct `KlokFaceIR -> .bin` compilation via `miwtool-bin`) compile it automatically.

## Project Structure

```text
klokfaces/
├── klokfaces/
│   ├── adapters/        # 4x-supersampled procedural adapters (Bauhaus, Drum, Industrial, Calendar, Divers, Maritime, Silk Ribbon, ...)
│   ├── ble/             # Xiaomi Vela v1 BLE uploader, token extractor & protobuf transport
│   ├── core/            # IR, catalog (95 faces), multi-shape layout, OLED AOD, animations, locales, script/RTL shaping
│   ├── exporters/       # 12 ecosystem exporters (zepp, hwt, fprj, wff, clock, ciq, pbw, ...)
│   └── ingest/          # Binary decoder for canonical .bin watchface seeds -> KlokFaceIR
├── faces/               # 95 canonical watchface seed folders (<slug>/<slug>.bin [+ <slug>_tr.bin])
├── devices/
│   └── registry.json    # Universal 50-profile / 166+ model device registry
├── previews/
│   ├── round/           # 95 circular dial previews (360×360)
│   ├── rect/            # 95 rectangular dial previews (336×400)
│   └── pill/            # 95 smartband pill previews (180×442)
├── assets/              # Shared high-res studio artwork & vector crests
├── docs/
│   ├── DEVELOPMENT.md   # Technical & BLE protocol notes
│   ├── patches/         # Upstream miwtool NumPy 2 / signed-int16 patch
│   └── images/          # 28 standalone watch mockups, 8 collection grids, live GIF & dynamic sheets
├── scripts/             # bootstrap.sh, build_device_mockups.py & build_previews.py
└── tests/               # Unified test suite (infra, multi-shape, localization & BLE protocol)
```

## Verification & Testing

```bash
.venv/bin/python -m klokfaces doctor
.venv/bin/python -m unittest discover -s tests -p "test_*.py" -v
```

See [ARCHITECTURE.md](ARCHITECTURE.md) and [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) for deeper technical notes.
