#!/usr/bin/env python3
"""
Klokfaces Real-Watch Hardware Mockup & Text-Free GitHub README Asset Generator.

Every generated image is 100% PURE VISUAL ARTWORK — zero baked titles, zero subtitles,
zero exporter badges, zero text inside any PNG or GIF! All names, groupings, and specs
live cleanly in Markdown/HTML underneath each image in README.md.

Outputs under `docs/images/`:
  - `devices/<slug>.png`              (28 crisp 560x560 pure real-watch mockups: 16 flagship + 4 Industrial + 8 Drum)
  - `bauhaus_colored.png`             (2x7 pure grid: 14 Bauhaus Daytime, Mint FIRST)
  - `bauhaus_dark_lume.png`           (3x5 pure grid: 15 Bauhaus Night Lume, Lavender FIRST)
  - `drum_daytime.png`                (2x7 pure grid: 14 Drum Daytime, Mint FIRST)
  - `drum_dark.png`                   (4x4 pure grid: 16 Drum Dark OLED, Crimson & Gold FIRST)
  - `collection_calendars.png`        (3x5 pure grid: 15 Monochrome Dark Calendars)
  - `collection_classic_luxury.png`   (1x4 pure grid: 4 Classic & Luxury faces)
  - `collection_companions.png`       (2x4 pure grid: 8 3D Companions & Character faces)
  - `collection_minimal_utility.png`  (1x7 pure grid: 7 Minimal, Sport & Retro Utility faces)
  - `animated_showcase.gif`           (3x3 pure live animated GIF of the 9 selected faces)
  - `dynamic_color_shifting.png`      (5x6 pure grid: Bauhaus Hourly, Drum Hourly, Daily Calendar)
"""

from __future__ import annotations

import argparse
import math
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Optional

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from klokfaces.core.catalog import (
    REPO_ROOT,
    load_device_registry,
    load_face_ir,
)
from klokfaces.core.ir import DataSource
from klokfaces.core.layout import adapt_face_to_target, render_ir_mockup

OUT_ROOT = REPO_ROOT / "docs" / "images"
DEV_OUT = OUT_ROOT / "devices"

BG_HEX = (13, 17, 23, 255)   # GitHub Dark #0D1117
CARD_BG = (22, 27, 34, 255)  # GitHub Dark Card #161B22
BORDER = (48, 54, 61, 255)   # GitHub Border #30363D


@dataclass(frozen=True)
class DeviceSpec:
    slug: str
    target_id: str
    face_slug: str
    lang: str
    shape_hint: Optional[str] = None
    corner_ratio_hint: Optional[float] = None
    sample_overrides: Optional[dict[DataSource, int]] = None
    chassis_slug: Optional[str] = None


# Highlights user favorites:
#   - `bauhaus_mint` on Redmi Watch 5 (leading Daytime Bauhaus)
#   - `bauhaus_lume_lavender` on Amazfit Balance (leading Night Lume Bauhaus)
#   - Full-height stretched `riviera_maritime` on Xiaomi Smart Band 10
#   - Renamed `cozy_plush` on Huawei Watch Fit 3
DEVICE_SPECS: list[DeviceSpec] = [
    DeviceSpec("redmi_watch_2_lite", "xiaomi-redmi-watch-2-lite", "bauhaus_white", "en"),
    DeviceSpec("amazfit_balance", "amazfit-round-480", "bauhaus_lume_lavender", "en"),
    DeviceSpec("amazfit_gts4", "amazfit-rect-390x450", "calendar_daily", "tr", sample_overrides={DataSource.DAY: 18}),
    DeviceSpec("redmi_watch_5", "xiaomi-redmi-watch-5", "bauhaus_mint", "en"),
    DeviceSpec("xiaomi_watch_s4", "xiaomi-watch-s3-s4", "diver_light", "en"),
    DeviceSpec("xiaomi_band_10", "xiaomi-band-10", "riviera_maritime", "en", shape_hint="pill"),
    DeviceSpec("wear_os_galaxy_watch", "wear-os-wff-450", "octopus", "tr", sample_overrides={DataSource.SECOND: 2}),
    DeviceSpec("apple_watch_ultra_2", "apple-watch-clockology-410x502", "ultratr", "tr", sample_overrides={DataSource.MINUTE: 9}),
    DeviceSpec("huawei_watch_gt5_pro", "huawei-round-466", "diver_indigo", "en"),
    DeviceSpec("huawei_watch_fit_3", "huawei-fit-408x480", "cozy_plush", "tr", sample_overrides={DataSource.SECOND: 2}),
    DeviceSpec("garmin_fenix_8", "garmin-ciq-454", "bauhaus_hourly_dark", "en", sample_overrides={DataSource.HOUR: 14, DataSource.MINUTE: 9}),
    DeviceSpec("watchmaker_galaxy_watch_3", "watchmaker-round-512", "silk_ribbon", "tr", sample_overrides={DataSource.SECOND: 2}),
    DeviceSpec("pebble_time", "pebble-time-144x168", "drum_crimson", "tr", sample_overrides={DataSource.WEEKDAY: 4}),
    DeviceSpec("banglejs_2", "banglejs-2", "bauhaus_noir", "en"),
    DeviceSpec("asteroidos_round", "asteroidos-round-400", "memoji", "tr", sample_overrides={DataSource.SECOND: 2}),
    DeviceSpec("web_standby", "web-round-480", "azure_sweep", "en", sample_overrides={DataSource.SECOND: 24}),
    # Industrial Desk Clocks (Light Putty-Stone — Rect + Round flagships)
    DeviceSpec("industrial_clock_1", "xiaomi-redmi-watch-5", "desk_analog", "en", chassis_slug="redmi_watch_5", sample_overrides={DataSource.HOUR: 10, DataSource.MINUTE: 9, DataSource.SECOND: 30}),
    DeviceSpec("industrial_clock_1_round", "amazfit-round-480", "desk_analog", "en", chassis_slug="amazfit_balance", sample_overrides={DataSource.HOUR: 10, DataSource.MINUTE: 9, DataSource.SECOND: 30}),
    DeviceSpec("industrial_digital_1", "xiaomi-redmi-watch-5", "desk_lcd", "en", chassis_slug="redmi_watch_5", sample_overrides={DataSource.HOUR: 10, DataSource.MINUTE: 9, DataSource.DAY: 18, DataSource.MONTH: 12, DataSource.STEPS: 8420}),
    DeviceSpec("industrial_digital_1_round", "amazfit-round-480", "desk_lcd", "en", chassis_slug="amazfit_balance", sample_overrides={DataSource.HOUR: 10, DataSource.MINUTE: 9, DataSource.DAY: 18, DataSource.MONTH: 12, DataSource.STEPS: 8420}),
    # Drum Daytime ("Pebble" style — 4 real-watch mockups: Rect + Round)
    DeviceSpec("drum_day_mint", "xiaomi-redmi-watch-5", "drum_day_mint", "tr", chassis_slug="redmi_watch_5", sample_overrides={DataSource.WEEKDAY: 4}),
    DeviceSpec("drum_day_mint_round", "amazfit-round-480", "drum_day_mint", "tr", chassis_slug="amazfit_balance", sample_overrides={DataSource.WEEKDAY: 4}),
    DeviceSpec("drum_day_white", "huawei-fit-408x480", "drum_day_white", "tr", chassis_slug="huawei_watch_fit_3", sample_overrides={DataSource.WEEKDAY: 4}),
    DeviceSpec("drum_day_navy_round", "xiaomi-watch-s3-s4", "drum_day_navy", "tr", chassis_slug="xiaomi_watch_s4", sample_overrides={DataSource.WEEKDAY: 4}),
    # Drum Dark OLED ("Pebble" style — 4 real-watch mockups: Rect + Round)
    DeviceSpec("drum_crimson", "xiaomi-redmi-watch-5", "drum_crimson", "tr", chassis_slug="redmi_watch_5", sample_overrides={DataSource.WEEKDAY: 4}),
    DeviceSpec("drum_crimson_round", "amazfit-round-480", "drum_crimson", "tr", chassis_slug="amazfit_balance", sample_overrides={DataSource.WEEKDAY: 4}),
    DeviceSpec("drum_gold", "amazfit-rect-390x450", "drum_gold", "tr", chassis_slug="amazfit_gts4", sample_overrides={DataSource.WEEKDAY: 4}),
    DeviceSpec("drum_gold_round", "huawei-round-466", "drum_gold", "tr", chassis_slug="huawei_watch_gt5_pro", sample_overrides={DataSource.WEEKDAY: 4}),
]

BAUHAUS_COLORED_SLUGS: list[str] = [
    "bauhaus_mint",
    "bauhaus_white",
    "bauhaus_mist",
    "bauhaus_navy",
    "bauhaus_green",
    "bauhaus_cyan",
    "bauhaus_peach",
    "bauhaus_yellow",
    "bauhaus_cream",
    "bauhaus_sage",
    "bauhaus_lavender",
    "bauhaus_slate",
    "bauhaus_noir",
    "bauhaus_hourly_light",
]

BAUHAUS_DARK_LUME_SLUGS: list[str] = [
    "bauhaus_lume_lavender",
    "bauhaus_lume_cyan",
    "bauhaus_lume_red",
    "bauhaus_lume_orange",
    "bauhaus_lume_pink",
    "bauhaus_lume_seafoam",
    "bauhaus_lume_sky",
    "bauhaus_lume_amber",
    "bauhaus_lume_green",
    "bauhaus_lume_aqua",
    "bauhaus_lume_yellow",
    "bauhaus_lume_lime",
    "bauhaus_lume_ice",
    "bauhaus_lume_white",
    "bauhaus_hourly_dark",
]

DRUM_DAYTIME_SLUGS: list[str] = [
    "drum_day_mint", "drum_day_white", "drum_day_mist", "drum_day_navy",
    "drum_day_green", "drum_day_cyan", "drum_day_peach",
    "drum_day_yellow", "drum_day_cream", "drum_day_sage", "drum_day_lavender",
    "drum_day_slate", "drum_day_noir", "drum_hourly_light",
]

DRUM_DARK_SLUGS: list[str] = [
    "drum_crimson", "drum_gold", "drum_orange", "drum_lavender",
    "drum_pink", "drum_seafoam", "drum_sky", "drum_cyan",
    "drum_amber", "drum_green", "drum_aqua", "drum_yellow",
    "drum_lime", "drum_ice", "drum_white", "drum_hourly_dark",
]

CALENDAR_COLLECTION_SLUGS: list[str] = [
    "calendar_red", "calendar_orange", "calendar_lavender", "calendar_pink", "calendar_seafoam",
    "calendar_sky", "calendar_cyan", "calendar_amber", "calendar_green", "calendar_aqua",
    "calendar_yellow", "calendar_lime", "calendar_ice", "calendar_white", "calendar_daily",
]

CLASSIC_LUXURY_SLUGS: list[str] = [
    "diver_light", "diver_indigo", "riviera_maritime", "clipper",
]

COMPANIONS_SLUGS: list[str] = [
    "silk_ribbon", "octopus", "cozy_plush", "memoji",
    "terracotta", "sunny_prism", "orb_bot", "polka_arms",
]

MINIMAL_UTILITY_SLUGS: list[str] = [
    "minimal_60", "numerals_duo", "azure_sweep", "ultratr", "actanalog", "utility", "retro_film",
]


def _detect_green_bbox(arr: np.ndarray) -> tuple[int, int, int, int, np.ndarray]:
    r = arr[:, :, 0].astype(np.int16)
    g = arr[:, :, 1].astype(np.int16)
    b = arr[:, :, 2].astype(np.int16)
    mask = (g > 115) & (g > r + 40) & (g > b + 40)
    m_pil = Image.fromarray((mask.astype(np.uint8) * 255), mode="L").filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))
    clean = np.asarray(m_pil) > 127
    if not clean.any():
        raise RuntimeError("No chroma-green screen found in chassis image!")
    ys, xs = np.where(clean)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1, clean


def _estimate_corner_radius(mask_crop: np.ndarray, bw: int, bh: int) -> float:
    max_r = min(bw, bh) // 2
    best = []
    for sy, sx in ((0, 0), (0, bw - 1), (bh - 1, 0), (bh - 1, bw - 1)):
        dy = 1 if sy == 0 else -1
        dx = 1 if sx == 0 else -1
        hit = 0
        for d in range(max_r):
            if mask_crop[sy + dy * d, sx + dx * d]:
                hit = d
                break
        best.append(hit / 0.2929)
    return max(0.0, min(float(max_r), float(np.median(best))))


def _make_analytical_screen_mask(bw: int, bh: int, shape: str, est_radius: float) -> Image.Image:
    ss = 4
    hi = Image.new("L", (bw * ss, bh * ss), 0)
    dr = ImageDraw.Draw(hi)
    if shape == "round":
        dr.ellipse([0, 0, bw * ss - 1, bh * ss - 1], fill=255)
    elif shape == "pill":
        dr.rounded_rectangle([0, 0, bw * ss - 1, bh * ss - 1], radius=(min(bw, bh) * ss) // 2, fill=255)
    else:
        dr.rounded_rectangle([0, 0, bw * ss - 1, bh * ss - 1], radius=int(round(est_radius * ss)), fill=255)
    return hi.resize((bw, bh), Image.Resampling.LANCZOS)


def _apply_sapphire_overlay(face_rgba: Image.Image, mask_l: Image.Image) -> Image.Image:
    bw, bh = face_rgba.size
    yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)
    u = xx / max(1.0, float(bw))
    v = yy / max(1.0, float(bh))
    sheen = np.exp(-(((u * 0.72 + v * 0.58) - 0.30) / 0.24) ** 2) * np.clip(1.0 - (u + v) * 0.55, 0.0, 1.0)
    ov = np.zeros((bh, bw, 4), dtype=np.uint8)
    ov[:, :, :3] = 255
    ov[:, :, 3] = np.clip(sheen * 16.0, 0, 16).astype(np.uint8)

    out = face_rgba.convert("RGBA").copy()
    out.alpha_composite(Image.fromarray(ov, mode="RGBA"))

    eroded = mask_l.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(2.2))
    rim_alpha = ImageChops.subtract(mask_l, eroded)
    rim_arr = np.zeros((bh, bw, 4), dtype=np.uint8)
    rim_arr[:, :, 3] = np.clip(np.asarray(rim_alpha).astype(np.float32) * 0.45, 0, 120).astype(np.uint8)
    out.alpha_composite(Image.fromarray(rim_arr, mode="RGBA"))
    return out


def _despill_and_normalize_bg(chassis: Image.Image, screen_bbox: tuple[int, int, int, int], shape: str, est_radius: float) -> Image.Image:
    arr = np.asarray(chassis.convert("RGBA")).copy()
    h, w, _ = arr.shape
    x0, y0, x1, y1 = screen_bbox

    full_m = Image.new("L", (w, h), 0)
    dr = ImageDraw.Draw(full_m)
    pad = 16
    if shape == "round":
        dr.ellipse([x0 - pad, y0 - pad, x1 + pad, y1 + pad], fill=255)
    elif shape == "pill":
        dr.rounded_rectangle([x0 - pad, y0 - pad, x1 + pad, y1 + pad], radius=(min(x1 - x0, y1 - y0) // 2) + pad, fill=255)
    else:
        dr.rounded_rectangle([x0 - pad, y0 - pad, x1 + pad, y1 + pad], radius=int(round(est_radius)) + pad, fill=255)
    rim_zone = np.asarray(full_m) > 0

    r = arr[:, :, 0].astype(np.int16)
    g = arr[:, :, 1].astype(np.int16)
    b = arr[:, :, 2].astype(np.int16)
    spill = rim_zone & (g > np.maximum(r, b) + 6)
    arr[spill, 1] = np.maximum(r[spill], b[spill]).astype(np.uint8)

    corners = np.concatenate([
        arr[:24, :24, :3].reshape(-1, 3),
        arr[:24, -24:, :3].reshape(-1, 3),
        arr[-24:, :24, :3].reshape(-1, 3),
        arr[-24:, -24:, :3].reshape(-1, 3),
    ], axis=0)
    bg_med = np.median(corners, axis=0)
    dist_bg = np.linalg.norm(arr[:, :, :3].astype(np.float32) - bg_med.astype(np.float32), axis=2)
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    yy, xx = np.mgrid[0:h, 0:w]
    outside_box = (xx < x0 - 10) | (xx > x1 + 10) | (yy < y0 - 10) | (yy > y1 + 10)
    blend = np.where(outside_box & (luma < 32), np.clip((26.0 - dist_bg) / 14.0, 0.0, 1.0), 0.0)[:, :, None]
    target_bg = np.array([13.0, 17.0, 23.0], dtype=np.float32)[None, None, :]
    arr[:, :, :3] = np.clip(arr[:, :, :3].astype(np.float32) * (1.0 - blend) + target_bg * blend, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGBA")


def composite_single_device(spec: DeviceSpec, chassis_path: Path, dev_map: dict, out_size: int = 560) -> Image.Image:
    chassis = Image.open(chassis_path).convert("RGBA")
    arr = np.asarray(chassis)
    x0, y0, x1, y1, clean_mask = _detect_green_bbox(arr)
    bw_raw, bh_raw = x1 - x0, y1 - y0

    target = dev_map[spec.target_id]
    shape = spec.shape_hint or target.shape
    mask_crop = clean_mask[y0:y1, x0:x1]
    est_r = _estimate_corner_radius(mask_crop, bw_raw, bh_raw)
    if shape == "rect" and spec.corner_ratio_hint is not None:
        est_r = bw_raw * spec.corner_ratio_hint

    pad = 2
    cx0, cy0 = max(0, x0 - pad), max(0, y0 - pad)
    cx1, cy1 = min(chassis.width, x1 + pad), min(chassis.height, y1 + pad)
    bw, bh = cx1 - cx0, cy1 - cy0

    despilled = _despill_and_normalize_bg(chassis, (cx0, cy0, cx1, cy1), shape, est_r + pad)

    src_ir = load_face_ir(spec.face_slug, lang=spec.lang)
    render_target = target
    if target.width < bw or target.height < bh:
        mult = max(2, math.ceil(max(bw / max(1, target.width), bh / max(1, target.height))))
        render_target = replace(
            target,
            width=target.width * mult,
            height=target.height * mult,
            corner_radius=target.corner_radius * mult,
        )
    adapted = adapt_face_to_target(src_ir, render_target, aod=False)
    sample = {DataSource.HOUR: 10, DataSource.MINUTE: 9, DataSource.SECOND: 24}
    if spec.sample_overrides:
        sample.update(spec.sample_overrides)
    face_im = render_ir_mockup(adapted, target_shape_mask=render_target, sample_values=sample)

    face_resized = face_im.convert("RGBA").resize((bw, bh), Image.Resampling.LANCZOS)
    mask_l = _make_analytical_screen_mask(bw, bh, shape, est_r + pad)
    face_glass = _apply_sapphire_overlay(face_resized, mask_l)

    layer = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    layer.paste(face_glass, (0, 0), mask_l)
    despilled.alpha_composite(layer, (cx0, cy0))
    return despilled.resize((out_size, out_size), Image.Resampling.LANCZOS).convert("RGB")


def build_pure_dial_grid(
    slugs: list[str],
    cols: int,
    dev_map: dict,
    out_path: Path,
    dev_id: str = "amazfit-round-466",
    dial_sz: int = 160,
    pad: int = 14,
    sample_overrides: Optional[dict[DataSource, int]] = None,
    lang: str = "en",
) -> None:
    """Pure visual dial grid on #0D1117 — ZERO baked text, headers, or labels."""
    rows = (len(slugs) + cols - 1) // cols
    cell = dial_sz + 14
    w = cols * cell + (cols + 1) * pad
    h = rows * cell + (rows + 1) * pad
    canvas = Image.new("RGBA", (w, h), BG_HEX)
    dr = ImageDraw.Draw(canvas)

    dev = dev_map[dev_id]
    sample = {DataSource.HOUR: 10, DataSource.MINUTE: 9, DataSource.SECOND: 24, DataSource.DAY: 18}
    if sample_overrides:
        sample.update(sample_overrides)
    for idx, slug in enumerate(slugs):
        r, c = divmod(idx, cols)
        x = pad + c * (cell + pad)
        y = pad + r * (cell + pad)
        dr.rounded_rectangle([x, y, x + cell, y + cell], radius=16, fill=CARD_BG, outline=BORDER, width=1)
        src_ir = load_face_ir(slug, lang=lang)
        adapted = adapt_face_to_target(src_ir, dev, aod=False)
        im = render_ir_mockup(adapted, target_shape_mask=dev, sample_values=sample).convert("RGBA")
        im.thumbnail((dial_sz, dial_sz), Image.Resampling.LANCZOS)
        canvas.alpha_composite(im, (x + (cell - im.width) // 2, y + (cell - im.height) // 2))

    canvas.convert("RGB").save(out_path, optimize=True)


def build_animated_showcase_gif(dev_map: dict, out_path: Path) -> None:
    """Pure visual 3x3 animated live GIF — ZERO baked text."""
    round_dev = dev_map["amazfit-round-466"]
    faces = [
        ("silk_ribbon", "en"),
        ("octopus", "tr"),
        ("cozy_plush", "tr"),
        ("memoji", "tr"),
        ("terracotta", "tr"),
        ("sunny_prism", "tr"),
        ("orb_bot", "tr"),
        ("azure_sweep", "en"),
        ("ultratr", "en"),
    ]
    adapted = [(slug, adapt_face_to_target(load_face_ir(slug, lang=lg), round_dev, aod=False)) for slug, lg in faces]

    cell, dial_sz, pad = 216, 198, 12
    gw = 3 * cell + 4 * pad
    gh = 3 * cell + 4 * pad
    base = Image.new("RGBA", (gw, gh), BG_HEX)
    dr = ImageDraw.Draw(base)
    for idx in range(9):
        r, c = divmod(idx, 3)
        x = pad + c * (cell + pad)
        y = pad + r * (cell + pad)
        dr.rounded_rectangle([x, y, x + cell, y + cell], radius=16, fill=CARD_BG, outline=BORDER, width=1)

    frames = []
    n_gif = 16
    for fi in range(n_gif):
        fr = base.copy()
        for idx, (slug, ir) in enumerate(adapted):
            r, c = divmod(idx, 3)
            x = pad + c * (cell + pad)
            y = pad + r * (cell + pad)
            if slug == "ultratr":
                vals = {DataSource.HOUR: 10, DataSource.MINUTE: (fi * 4) % 60, DataSource.SECOND: 0}
            elif slug == "azure_sweep":
                vals = {DataSource.HOUR: 10, DataSource.MINUTE: 9, DataSource.SECOND: int(round((fi / float(n_gif)) * 60)) % 60}
            else:
                vals = {DataSource.HOUR: 10, DataSource.MINUTE: 9, DataSource.SECOND: fi % 8}
            im = render_ir_mockup(ir, round_dev, vals).resize((dial_sz, dial_sz), Image.Resampling.LANCZOS)
            fr.alpha_composite(im, (x + (cell - dial_sz) // 2, y + (cell - dial_sz) // 2))
        frames.append(fr.convert("P", palette=Image.Palette.ADAPTIVE, colors=256))

    frames[0].save(
        out_path,
        save_all=True,
        append_images=frames[1:],
        duration=90,
        loop=0,
        disposal=2,
        optimize=False,
    )


def build_dynamic_color_shifting(dev_map: dict, out_path: Path) -> None:
    """Pure visual 5x6 grid: Bauhaus Hourly, Drum Hourly, Daily Calendar — ZERO baked text."""
    round_dev = dev_map["amazfit-round-466"]
    rect_dev = dev_map["xiaomi-redmi-watch-5"]
    rows_spec = [
        ("bauhaus_hourly_dark", round_dev, "en", DataSource.HOUR, [0, 2, 4, 6, 8, 10]),
        ("bauhaus_hourly_light", round_dev, "en", DataSource.HOUR, [0, 2, 4, 6, 8, 10]),
        ("drum_hourly_dark", rect_dev, "tr", DataSource.HOUR, [0, 2, 4, 6, 8, 10]),
        ("drum_hourly_light", rect_dev, "tr", DataSource.HOUR, [0, 2, 4, 6, 8, 10]),
        ("calendar_daily", round_dev, "en", DataSource.DAY, [1, 3, 5, 7, 9, 11]),
    ]
    dial, pad = 152, 14
    w = 6 * dial + 7 * pad
    h = len(rows_spec) * dial + (len(rows_spec) + 1) * pad
    canvas = Image.new("RGBA", (w, h), BG_HEX)

    for ri, (slug, dev, lg, src_k, vals_list) in enumerate(rows_spec):
        ir = adapt_face_to_target(load_face_ir(slug, lang=lg), dev, aod=False)
        y = pad + ri * (dial + pad)
        for ci, val in enumerate(vals_list):
            x = pad + ci * (dial + pad)
            s = {DataSource.HOUR: 10, DataSource.MINUTE: 9, DataSource.DAY: 18, DataSource.WEEKDAY: 4}
            s[src_k] = val
            im = render_ir_mockup(ir, dev, s).convert("RGBA")
            im.thumbnail((dial, dial), Image.Resampling.LANCZOS)
            canvas.alpha_composite(im, (x + (dial - im.width) // 2, y + (dial - im.height) // 2))

    canvas.convert("RGB").save(out_path, optimize=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--chassis-dir", type=Path, required=True, help="Directory containing <slug>.jpg / <slug>.png hardware chassis")
    parser.add_argument("--devices-only", action="store_true", help="Regenerate only docs/images/devices/*.png mockups")
    args = parser.parse_args()

    DEV_OUT.mkdir(parents=True, exist_ok=True)
    dev_map = {d.id: d for d in load_device_registry()}

    for spec in DEVICE_SPECS:
        ch_path = None
        ch_stem = spec.chassis_slug or spec.slug
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            p = args.chassis_dir / f"{ch_stem}{ext}"
            if p.is_file():
                ch_path = p
                break
        if ch_path is None:
            raise FileNotFoundError(f"Missing chassis file for '{ch_stem}' in {args.chassis_dir}")
        out_file = DEV_OUT / f"{spec.slug}.png"
        im_hi = composite_single_device(spec, ch_path, dev_map, out_size=560)
        im_hi.save(out_file, optimize=True)
        print(f"  [OK] {out_file.relative_to(REPO_ROOT)} ({out_file.stat().st_size // 1024} KB)")

    if args.devices_only:
        return

    build_pure_dial_grid(BAUHAUS_COLORED_SLUGS, cols=7, dev_map=dev_map, out_path=OUT_ROOT / "bauhaus_colored.png", dev_id="amazfit-round-466", dial_sz=152, pad=12)
    print("  [OK] docs/images/bauhaus_colored.png")
    build_pure_dial_grid(BAUHAUS_DARK_LUME_SLUGS, cols=5, dev_map=dev_map, out_path=OUT_ROOT / "bauhaus_dark_lume.png", dev_id="amazfit-round-466", dial_sz=168, pad=14)
    print("  [OK] docs/images/bauhaus_dark_lume.png")
    build_pure_dial_grid(DRUM_DAYTIME_SLUGS, cols=7, dev_map=dev_map, out_path=OUT_ROOT / "drum_daytime.png", dev_id="xiaomi-redmi-watch-5", dial_sz=152, pad=12, sample_overrides={DataSource.WEEKDAY: 4}, lang="tr")
    print("  [OK] docs/images/drum_daytime.png")
    build_pure_dial_grid(DRUM_DARK_SLUGS, cols=4, dev_map=dev_map, out_path=OUT_ROOT / "drum_dark.png", dev_id="xiaomi-redmi-watch-5", dial_sz=172, pad=14, sample_overrides={DataSource.WEEKDAY: 4}, lang="tr")
    print("  [OK] docs/images/drum_dark.png")
    build_pure_dial_grid(CALENDAR_COLLECTION_SLUGS, cols=5, dev_map=dev_map, out_path=OUT_ROOT / "collection_calendars.png", dev_id="xiaomi-redmi-watch-5", dial_sz=168, pad=14)
    print("  [OK] docs/images/collection_calendars.png")
    build_pure_dial_grid(CLASSIC_LUXURY_SLUGS, cols=4, dev_map=dev_map, out_path=OUT_ROOT / "collection_classic_luxury.png", dev_id="xiaomi-redmi-watch-5", dial_sz=186, pad=14)
    print("  [OK] docs/images/collection_classic_luxury.png")
    build_pure_dial_grid(COMPANIONS_SLUGS, cols=4, dev_map=dev_map, out_path=OUT_ROOT / "collection_companions.png", dev_id="xiaomi-redmi-watch-5", dial_sz=186, pad=14, sample_overrides={DataSource.SECOND: 2})
    print("  [OK] docs/images/collection_companions.png")
    build_pure_dial_grid(MINIMAL_UTILITY_SLUGS, cols=7, dev_map=dev_map, out_path=OUT_ROOT / "collection_minimal_utility.png", dev_id="xiaomi-redmi-watch-5", dial_sz=154, pad=12)
    print("  [OK] docs/images/collection_minimal_utility.png")
    legacy_grid = OUT_ROOT / "catalog_collections.png"
    if legacy_grid.exists():
        legacy_grid.unlink()
    build_dynamic_color_shifting(dev_map, OUT_ROOT / "dynamic_color_shifting.png")
    print("  [OK] docs/images/dynamic_color_shifting.png")
    build_animated_showcase_gif(dev_map, OUT_ROOT / "animated_showcase.gif")
    print("  [OK] docs/images/animated_showcase.gif")


if __name__ == "__main__":
    main()
