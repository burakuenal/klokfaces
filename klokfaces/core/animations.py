"""
Bespoke Seamless-Loop Animation Builders for the User's Curated Watchfaces.

Each builder produces `n_frames=8` periodic RGBA frames (`phase = 2π * i / n_frames`)
with bounded in-process caching so shared target resolutions export rapidly across
all 12 store-free smartwatch ecosystems.
"""

from __future__ import annotations

import math
from typing import Optional

import numpy as np
from PIL import Image, ImageDraw

from klokfaces.core.catalog import REPO_ROOT

_CACHE: dict[tuple, list[Image.Image]] = {}
_CACHE_MAX = 48


def _cache_put(key: tuple, frames: list[Image.Image]) -> None:
    if len(_CACHE) >= _CACHE_MAX:
        _CACHE.pop(next(iter(_CACHE)))
    _CACHE[key] = frames


def _cover_fill_bob(
    src_im: Image.Image,
    tw: int,
    th: int,
    v_bias: float,
    zoom: float = 1.0,
) -> Image.Image:
    sw, sh = src_im.size
    sc_cov = max(tw / max(1, sw), th / max(1, sh)) * zoom
    crop_w = min(float(sw), tw / sc_cov)
    crop_h = min(float(sh), th / sc_cov)
    x0 = max(0.0, (sw - crop_w) * 0.5)
    y0 = max(0.0, min(sh - crop_h, (sh - crop_h) * v_bias))
    return src_im.transform(
        (tw, th),
        Image.Transform.EXTENT,
        (x0, y0, x0 + crop_w, y0 + crop_h),
        resample=Image.Resampling.BICUBIC,
    ).convert("RGBA")


def render_cozy_plush_backdrop(
    raw: Image.Image,
    tw: int,
    th: int,
    scale: float,
    off_y: float,
    zoom: float = 1.0,
    dy_frac: float = 0.0,
) -> Image.Image:
    """Frame Cozy Plush generously edge-to-edge right below top-right HH:MM across rect, round, and pill."""
    crown_frac = 0.174  # exact first lit pixel row in assets/cozy_plush_bg_raw.jpg
    crown_y = off_y + 46.0 * scale
    aspect = raw.height / max(1.0, float(raw.width))

    is_square_round = abs(tw - th) <= max(tw, th) * 0.06
    width_mult = 0.96 if is_square_round else 1.05
    min_w_for_width = max(tw * width_mult, 336.0 * scale)
    min_h_for_bottom = max(1.0, (th - crown_y + 4.0) / (1.0 - crown_frac))
    min_w_for_bottom = min_h_for_bottom / aspect

    fit_w = max(4, int(round(max(min_w_for_width, min_w_for_bottom) * zoom)))
    fit_h = max(4, int(round(fit_w * aspect)))
    resized = raw.resize((fit_w, fit_h), Image.Resampling.BICUBIC)
    canvas = Image.new("RGBA", (tw, th), (0, 0, 0, 255))
    px = (tw - fit_w) // 2
    py = int(round(crown_y - fit_h * crown_frac + fit_h * dy_frac))
    canvas.alpha_composite(resized, (px, py))

    # Crush JPEG compression noise on pure black top headroom to crisp OLED #000000
    arr = np.asarray(canvas).copy()
    near_blk = (arr[:, :, 0] < 12) & (arr[:, :, 1] < 12) & (arr[:, :, 2] < 12)
    arr[near_blk, :3] = 0
    return Image.fromarray(arr, mode="RGBA")


def build_cozy_plush_anim_frames(
    src_static_im: Image.Image,
    src_static_x: int,
    src_static_y: int,
    tw: int,
    th: int,
    scale: float,
    off_x: float,
    off_y: float,
    colon_im: Optional[Image.Image],
    colon_pos: tuple[int, int],
    n_frames: int = 8,
) -> list[Image.Image]:
    """Cozy breathing plush companion with pure `#000000` top headroom and rock-steady bottom buttons."""
    key = ("cozy_plush", tw, th, int(round(scale * 100)), int(round(off_x)), int(round(off_y)), n_frames)
    if key in _CACHE:
        base_frames = _CACHE[key]
    else:
        raw_path = REPO_ROOT / "assets" / "cozy_plush_bg_raw.jpg"
        raw = Image.open(raw_path).convert("RGBA") if raw_path.is_file() else src_static_im.convert("RGBA")

        # Extract the 3 crisp dark glass circular buttons once from `src_static_im`
        btns: list[tuple[Image.Image, int, int]] = []
        r_src = 36.0
        for bx in (54, 160, 266):
            by = 314 - src_static_y
            x0 = max(0, int(round(bx - r_src)))
            y0 = max(0, int(round(by - r_src)))
            x1 = min(src_static_im.width, int(round(bx + r_src)))
            y1 = min(src_static_im.height, int(round(by + r_src)))
            if x1 <= x0 or y1 <= y0:
                continue
            crop = src_static_im.crop((x0, y0, x1, y1))
            cw, ch = crop.size
            m = Image.new("L", (cw * 4, ch * 4), 0)
            ImageDraw.Draw(m).ellipse([2, 2, cw * 4 - 3, ch * 4 - 3], fill=255)
            m = m.resize((cw, ch), Image.Resampling.LANCZOS)
            btn = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
            btn.paste(crop, (0, 0), m)
            sw_b = max(2, int(round(cw * scale)))
            sh_b = max(2, int(round(ch * scale)))
            btns.append((
                btn.resize((sw_b, sh_b), Image.Resampling.LANCZOS),
                int(round(off_x + (src_static_x + x0) * scale)),
                int(round(off_y + (src_static_y + y0) * scale)),
            ))

        base_frames = []
        for i in range(n_frames):
            ph = (2.0 * math.pi * i) / float(n_frames)
            if raw_path.is_file():
                canvas = render_cozy_plush_backdrop(
                    raw, tw, th, scale, off_y,
                    zoom=1.0 + 0.014 * math.sin(ph),
                    dy_frac=0.015 * math.sin(ph - 0.5),
                )
            else:
                canvas = _cover_fill_bob(raw, tw, th, 0.40 + 0.02 * math.sin(ph), 1.0 + 0.014 * math.sin(ph))
            for btn_s, dx, dy in btns:
                canvas.alpha_composite(btn_s, (dx, dy))
            base_frames.append(canvas)
        _cache_put(key, base_frames)

    out: list[Image.Image] = []
    for bf in base_frames:
        fr = bf.copy()
        if colon_im is not None:
            fr.alpha_composite(colon_im, colon_pos)
        out.append(fr)
    return out


def build_memoji_anim_frames(
    src_im: Image.Image,
    tw: int,
    th: int,
    colon_im: Optional[Image.Image],
    colon_pos: tuple[int, int],
    n_frames: int = 8,
) -> list[Image.Image]:
    """Floating 3D unicorn with pulsing violet spotlight and shimmering rainbow-horn glint."""
    key = ("memoji", tw, th, n_frames)
    if key in _CACHE:
        base_frames = _CACHE[key]
    else:
        # Use the clean unicorn sprite from `memoji.bin` directly on pure #000000 (no hard box masks!)
        base_src = src_im.convert("RGBA")
        sw, sh = base_src.size
        yy, xx = np.mgrid[0:th, 0:tw].astype(np.float32)

        base_frames = []
        for i in range(n_frames):
            ph = (2.0 * math.pi * i) / float(n_frames)
            zoom = 1.0 + 0.020 * math.sin(ph - 0.5)
            fit_s = min((tw * 0.86) / max(1, sw), (th * 0.72) / max(1, sh)) * zoom
            rw = max(2, int(round(sw * fit_s)))
            rh = max(2, int(round(sh * fit_s)))
            rs = base_src.resize((rw, rh), Image.Resampling.BICUBIC)
            fr = Image.new("RGBA", (tw, th), (0, 0, 0, 255))
            px = (tw - rw) // 2
            py = int(round(th * 0.255)) + int(round(th * 0.018 * math.sin(ph)))
            fr.alpha_composite(rs, (px, py))

            arr = np.asarray(fr).astype(np.float32)
            rgb = arr[:, :, :3]
            mx = rgb.max(axis=2)
            mn = rgb.min(axis=2)
            sat = (mx - mn) / np.maximum(1.0, mx)
            luma = (0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]) / 255.0

            # Smooth violet halo breath (no rectangular box)
            violet_w = np.clip((rgb[:, :, 2] - np.maximum(rgb[:, :, 0], rgb[:, :, 1])) / 45.0, 0.0, 1.0) * np.clip((luma - 0.02) / 0.12, 0.0, 1.0)
            rgb = rgb * (1.0 + 0.10 * math.cos(ph) * violet_w[:, :, None])

            # Smooth Gaussian-elliptical rainbow horn glint (no hard box edges)
            if i < 5:
                cx_h = tw * 0.50
                cy_h = py + rh * 0.30
                rx_h = max(4.0, rw * 0.10)
                ry_h = max(6.0, rh * 0.15)
                horn_env = np.exp(-(((xx - cx_h) / rx_h) ** 2 + ((yy - cy_h) / ry_h) ** 2))
                rainbow_sat = np.clip((sat - 0.38) / 0.25, 0.0, 1.0)
                u_h = (xx - cx_h) / (2.0 * rx_h) + (yy - cy_h) / (2.0 * ry_h)
                pos = -0.6 + (i / 4.0) * 1.2
                glint = np.exp(-((u_h - pos) / 0.30) ** 2) * horn_env * rainbow_sat * 0.45
                rgb = np.clip(rgb + np.array([255.0, 250.0, 232.0], dtype=np.float32)[None, None, :] * glint[:, :, None], 0.0, 255.0)

            arr[:, :, :3] = np.clip(rgb, 0.0, 255.0)
            base_frames.append(Image.fromarray(arr.astype(np.uint8), mode="RGBA"))
        _cache_put(key, base_frames)

    out: list[Image.Image] = []
    for bf in base_frames:
        fr = bf.copy()
        if colon_im is not None:
            fr.alpha_composite(colon_im, colon_pos)
        out.append(fr)
    return out


def build_terracotta_emblem_frames(emblem_im: Image.Image, sw: int, sh: int, n_frames: int = 8) -> list[Image.Image]:
    """Organic breathing & floating terracotta loop emblem inside padded `(sw, sh)` sprite box."""
    src_rs = emblem_im.convert("RGBA")
    frames: list[Image.Image] = []
    for i in range(n_frames):
        ph = (2.0 * math.pi * i) / float(n_frames)
        sc = 0.90 + 0.035 * math.sin(ph)
        rw = max(2, int(round(sw * sc)))
        rh = max(2, int(round(sh * sc)))
        im = src_rs.resize((rw, rh), Image.Resampling.BICUBIC)
        arr = np.asarray(im).astype(np.float32)
        warm = 1.0 + 0.08 * math.sin(ph)
        arr[:, :, :3] = np.clip(arr[:, :, :3] * warm, 0.0, 255.0)
        im = Image.fromarray(arr.astype(np.uint8), mode="RGBA")
        box = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        dx = (sw - rw) // 2
        dy = (sh - rh) // 2 + int(round(sh * 0.032 * math.sin(ph - 0.5)))
        box.alpha_composite(im, (dx, max(0, min(sh - rh, dy))))
        frames.append(box)
    return frames


def build_sunny_prism_frames(buddy_im: Image.Image, sw: int, sh: int, n_frames: int = 8) -> list[Image.Image]:
    """Cheerful breathing squash-and-stretch bob anchored near the bottom bow-tie."""
    src_rs = buddy_im.convert("RGBA")
    frames: list[Image.Image] = []
    for i in range(n_frames):
        ph = (2.0 * math.pi * i) / float(n_frames)
        sy = 0.92 + 0.028 * math.sin(ph)
        sx = 0.92 - 0.016 * math.sin(ph)
        rw = max(2, int(round(sw * sx)))
        rh = max(2, int(round(sh * sy)))
        im = src_rs.resize((rw, rh), Image.Resampling.BICUBIC)
        arr = np.asarray(im).astype(np.float32)
        glow = 1.0 + 0.06 * math.sin(ph)
        arr[:, :, :3] = np.clip(arr[:, :, :3] * glow, 0.0, 255.0)
        im = Image.fromarray(arr.astype(np.uint8), mode="RGBA")
        box = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        dx = (sw - rw) // 2
        dy_anchor = int(round(sh * 0.96 - rh)) + int(round(sh * 0.018 * math.sin(ph - 0.6)))
        box.alpha_composite(im, (dx, max(0, min(sh - rh, dy_anchor))))
        frames.append(box)
    return frames


def build_orb_bot_frames(orb_im: Image.Image, sw: int, sh: int, n_frames: int = 8) -> list[Image.Image]:
    """Zero-gravity floating Orb Bot with gentle head tilt and gold star badge shimmer."""
    src_rs = orb_im.convert("RGBA").resize((max(4, int(round(sw * 0.90))), max(4, int(round(sh * 0.90)))), Image.Resampling.LANCZOS)
    frames: list[Image.Image] = []
    for i in range(n_frames):
        ph = (2.0 * math.pi * i) / float(n_frames)
        ang = 2.6 * math.sin(ph)
        rot = src_rs.rotate(ang, resample=Image.Resampling.BICUBIC, expand=False)
        arr = np.asarray(rot).astype(np.float32)
        rh, rw = arr.shape[:2]
        yy, xx = np.mgrid[0:rh, 0:rw].astype(np.float32)
        # Diagonal champagne-gold shimmer across lower-right gold star badge only
        badge_mask = (xx > rw * 0.50) & (yy > rh * 0.50) & (arr[:, :, 0] > arr[:, :, 2] * 1.45) & (arr[:, :, 3] > 20)
        if i < 5 and badge_mask.any():
            u = ((xx / max(1.0, rw)) - 0.50) + ((yy / max(1.0, rh)) - 0.50)
            pos = -0.1 + (i / 4.0) * 1.15
            glint = np.exp(-((u - pos) / 0.16) ** 2) * badge_mask.astype(np.float32) * 0.55
            arr[:, :, :3] = np.clip(arr[:, :, :3] + np.array([255.0, 248.0, 212.0], dtype=np.float32)[None, None, :] * glint[:, :, None], 0.0, 255.0)
        rot = Image.fromarray(arr.astype(np.uint8), mode="RGBA")
        box = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        dx = (sw - rw) // 2
        dy = (sh - rh) // 2 + int(round(sh * 0.032 * math.sin(ph - 0.4)))
        box.alpha_composite(rot, (dx, max(0, min(sh - rh, dy))))
        frames.append(box)
    return frames
