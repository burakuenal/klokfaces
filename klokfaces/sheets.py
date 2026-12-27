"""
Multi-Device Active + AOD Studio Comparison Sheet Generator.

Supports both a compact 5-column horizontal strip (`DEFAULT_SHOWCASE_TARGETS`) and a
complete 7-Ecosystem / 8-Device 2×4 grid (`ALL_ECOSYSTEM_TARGETS`) covering every
store-free smartwatch & smartband ecosystem in `devices/registry.json`.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont

from klokfaces.core.catalog import TargetDeviceProfile, load_device_registry, load_face_ir
from klokfaces.core.layout import adapt_face_to_target
from klokfaces.core.text_shaping import resolve_font

DEFAULT_SHOWCASE_TARGETS = (
    "xiaomi-redmi-watch-2-lite",
    "xiaomi-redmi-watch-5",
    "amazfit-round-466",
    "wear-os-wff-450",
    "xiaomi-band-8-9",
)

# Covers 100% of the 12 store-free ecosystems (1 flagship profile per ecosystem in 3×4 grid)
ALL_ECOSYSTEM_TARGETS = (
    "amazfit-round-466",               # 1. Amazfit / Zepp OS (.zpk)
    "huawei-round-466",                # 2. Huawei / Honor HarmonyOS (.hwt)
    "xiaomi-redmi-watch-2-lite",       # 3. Xiaomi Vela v1 (.bin)
    "xiaomi-redmi-watch-5",            # 4. Xiaomi HyperOS (.fprj.zip)
    "wear-os-wff-450",                 # 5. Wear OS 4/5/6 WFF (.wff.zip)
    "watchmaker-round-512",            # 6. WatchMaker — Tizen & Wear OS (.watch)
    "apple-watch-clockology-416x496",  # 7. Apple Watch Clockology (.clock)
    "garmin-ciq-454",                  # 8. Garmin Connect IQ (.garmin.zip)
    "pebble-time-2-200x228",           # 9. PebbleOS / Core Devices (.pebble.zip)
    "banglejs-2",                      # 10. Bangle.js 2 WebBLE (.bangle.zip)
    "asteroidos-round-400",            # 11. AsteroidOS Linux/QML (.asteroid.zip)
    "web-round-480",                   # 12. Web / StandBy HTML5 (.html)
)

_ECOSYSTEM_BADGES: dict[str, str] = {
    "amazfit-round-466": "1. Amazfit / Zepp OS",
    "huawei-round-466": "2. Huawei / Honor (.hwt)",
    "xiaomi-redmi-watch-2-lite": "3. Xiaomi Vela v1",
    "xiaomi-redmi-watch-5": "4. Xiaomi HyperOS",
    "wear-os-wff-450": "5. Wear OS 4 / 5 / 6 (WFF)",
    "watchmaker-round-512": "6. WatchMaker (Tizen/Wear)",
    "apple-watch-clockology-416x496": "7. Apple Watch (Clockology)",
    "garmin-ciq-454": "8. Garmin Connect IQ",
    "pebble-time-2-200x228": "9. PebbleOS / Core Devices",
    "banglejs-2": "10. Bangle.js 2 (Espruino)",
    "asteroidos-round-400": "11. AsteroidOS (Linux/QML)",
    "web-round-480": "12. Web / StandBy HTML5",
}


def _load_ui_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    return resolve_font(
        "KlokFaces 123",
        size,
        style="sans",
        weight=700 if bold else 400,
    )


def generate_comparison_sheet(
    slug: str,
    lang: str = "en",
    out_path: Optional[Path] = None,
    target_ids: tuple[str, ...] = DEFAULT_SHOWCASE_TARGETS,
    max_cols: int = 5,
) -> Path:
    devs = {d.id: d for d in load_device_registry()}
    src_ir = load_face_ir(slug, lang=lang)

    entries: list[tuple[TargetDeviceProfile, Optional[Image.Image], Optional[Image.Image]]] = []
    for tid in target_ids:
        dev = devs[tid]
        act_ir = adapt_face_to_target(src_ir, dev, aod=False)
        aod_im = None
        if dev.aod_supported and dev.exporter != "miwtool-bin":
            aod_ir = adapt_face_to_target(src_ir, dev, aod=True)
            aod_im = aod_ir.mockup_image
        entries.append((dev, act_ir.mockup_image, aod_im))

    bg = (13, 15, 21, 255)
    card_bg = (23, 27, 37, 255)
    card_border = (48, 55, 74, 255)
    aod_box_bg = (16, 19, 27, 255)
    txt_title = (243, 246, 252, 255)
    txt_sub = (154, 164, 184, 255)
    txt_accent = (56, 189, 248, 255)
    txt_eco = (247, 198, 22, 255)

    font_h1 = _load_ui_font(28, bold=True)
    font_eco = _load_ui_font(13, bold=True)
    font_title = _load_ui_font(16, bold=True)
    font_sub = _load_ui_font(13, bold=False)

    cols = min(max_cols, len(entries))
    rows = math.ceil(len(entries) / cols)
    col_w = 304
    card_h = 616
    gap_x = 22
    gap_y = 24
    pad_x = 34
    header_h = 102

    sheet_w = pad_x * 2 + cols * col_w + (cols - 1) * gap_x
    sheet_h = header_h + rows * card_h + (rows - 1) * gap_y + 34

    sheet = Image.new("RGBA", (sheet_w, sheet_h), bg)
    dr = ImageDraw.Draw(sheet)

    dr.text(
        (pad_x, 24),
        f"Klokfaces — {src_ir.title} ({src_ir.lang.upper()}) · Tüm Mağazasız Ekosistem Çıktıları",
        fill=txt_title,
        font=font_h1,
    )
    dr.text(
        (pad_x, 62),
        f"{len({d.exporter for d, _, _ in entries})} Ekosistem ({len(entries)} Donanım Profili) · Otomatik Çerçeve Geometrisi (Round / Rect / Pill / Square) + OLED AOD",
        fill=txt_sub,
        font=font_sub,
    )

    def draw_centered(cx: int, y: int, text: str, font, fill) -> None:
        bb = dr.textbbox((0, 0), text, font=font)
        dr.text((cx - (bb[2] - bb[0]) // 2, y), text, fill=fill, font=font)

    def paste_scaled(cx: int, top_y: int, box_h: int, img: Image.Image, max_w: int, max_h: int) -> None:
        ratio = min(max_w / img.width, max_h / img.height)
        nw = max(1, int(round(img.width * ratio)))
        nh = max(1, int(round(img.height * ratio)))
        resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
        sheet.alpha_composite(resized, (cx - nw // 2, top_y + (box_h - nh) // 2))

    for idx, (dev, act_im, aod_im) in enumerate(entries):
        r_idx = idx // cols
        c_idx = idx % cols
        x0 = pad_x + c_idx * (col_w + gap_x)
        y0 = header_h + r_idx * (card_h + gap_y)
        cx = x0 + col_w // 2

        dr.rounded_rectangle([x0, y0, x0 + col_w, y0 + card_h], radius=18, fill=card_bg, outline=card_border, width=2)

        eco_lbl = _ECOSYSTEM_BADGES.get(dev.id, dev.family)
        short_model = dev.model.split("(")[0].split("/")[0].strip()[:26]
        draw_centered(cx, y0 + 14, eco_lbl, font_eco, txt_eco)
        draw_centered(cx, y0 + 35, short_model, font_title, txt_title)
        draw_centered(cx, y0 + 58, f"{dev.width}×{dev.height} · {dev.shape} · {dev.package_ext}", font_sub, txt_accent)

        if act_im is not None:
            paste_scaled(cx, y0 + 84, 276, act_im, max_w=244, max_h=264)

        # Bottom sub-card inside each device column: OLED AOD preview
        ay0 = y0 + 372
        ah = 228
        dr.rounded_rectangle(
            [x0 + 14, ay0, x0 + col_w - 14, ay0 + ah],
            radius=13,
            fill=aod_box_bg,
            outline=(38, 44, 58, 255),
            width=1,
        )
        if aod_im is None:
            draw_centered(cx, ay0 + 16, "Always-On Display (AOD)", font_sub, txt_sub)
            draw_centered(cx, ay0 + 106, f"Bu hedefte aktif ekran kullanılır ({dev.display_type.upper()})", font_sub, (108, 118, 138, 255))
        else:
            draw_centered(cx, ay0 + 12, "OLED AOD Çıktısı (Yanma Korumalı)", font_sub, txt_sub)
            paste_scaled(cx, ay0 + 36, 182, aod_im, max_w=172, max_h=172)

    if out_path is None:
        suffix = "all_ecosystems" if len(entries) >= 7 else "comparison"
        out_path = Path("dist") / "sheets" / f"{slug}_{src_ir.lang}_{suffix}.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)
    return out_path
