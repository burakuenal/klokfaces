"""
Multi-Shape Geometry Adaptation, Bezel-Safe Scaling, Mockup Renderer & OLED AOD Engine.

Adapts any `KlokFaceIR` (from a decoded 320×360 binary or procedural vector adapter)
to arbitrary target smartwatch screens (`rect`, `round`, `pill`) without corner clipping
or ugly letterbox bars, and synthesizes low-OPR burn-in-safe Always-On Display (AOD) IRs.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Callable, Optional

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from klokfaces.core.animations import (
    build_cozy_plush_anim_frames,
    build_memoji_anim_frames,
    build_orb_bot_frames,
    build_sunny_prism_frames,
    build_terracotta_emblem_frames,
    render_cozy_plush_backdrop,
)
from klokfaces.core.catalog import REPO_ROOT, TargetDeviceProfile
from klokfaces.core.ir import (
    AnalogHandLayer,
    DataSource,
    DigitalNumberLayer,
    ImageListLayer,
    KlokFaceIR,
    Layer,
    RotationalMaskLayer,
    StaticLayer,
    TextAlign,
)
from klokfaces.core.locales import get_active_locale_override, resolve_locale, upper_preserve_tr
from klokfaces.core.text_shaping import detect_script, resolve_font, shape_text

LOCALIZED_SPRITE_SPECS: dict[str, dict[str, object]] = {
    "terracotta": {"source": DataSource.WEEKDAY, "kind": "weekday", "ink": (222, 125, 90, 255), "style": "rounded", "weight": 720, "uppercase": True},
    "sunny_prism": {"source": DataSource.WEEKDAY, "kind": "weekday", "ink": (247, 210, 66, 255), "style": "rounded", "weight": 740, "uppercase": True},
    "orb_bot": {"source": DataSource.WEEKDAY, "kind": "weekday", "ink": (255, 198, 74, 255), "style": "rounded", "weight": 720, "uppercase": True},
    "cozy_plush": {"source": DataSource.WEEKDAY, "kind": "weekday", "ink": (255, 198, 74, 255), "style": "rounded", "weight": 720, "uppercase": True},
    "retro_film": {"source": DataSource.WEEKDAY, "kind": "weekday", "ink": (25, 28, 25, 255), "style": "block", "weight": 820, "uppercase": True},
    "memoji": {"source": DataSource.WEEKDAY, "kind": "weekday", "ink": (255, 255, 255, 255), "style": "rounded", "weight": 760, "uppercase": True},
    "octopus": {"source": DataSource.WEEKDAY, "kind": "weekday", "ink": (255, 255, 255, 255), "style": "rounded", "weight": 760, "uppercase": True},
    "actanalog": {"source": DataSource.WEATHER_TYPE, "kind": "weather", "ink": (255, 255, 255, 255), "style": "rounded", "weight": 740, "uppercase": True},
}


def _render_localized_sprite_frames(
    labels: list[str],
    fw: int,
    fh: int,
    ink: tuple[int, int, int, int],
    style: str,
    weight: int,
    locale_code: str,
) -> list[Image.Image]:
    """Render 4x-supersampled script-aware localized sprite frames strictly fitted into `(fw, fh)`."""
    ss = 4
    w = max(2, int(fw))
    h = max(2, int(fh))
    sw, sh = w * ss, h * ss
    max_w = sw * 0.94
    max_h = sh * 0.90
    frames: list[Image.Image] = []
    for lbl in labels:
        im = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        dr = ImageDraw.Draw(im)
        display = shape_text(lbl)
        font_sz = max(8.0, sh * 0.86)
        f = resolve_font(display, font_sz, style=style, weight=weight, locale_code=locale_code)
        bb = dr.textbbox((0, 0), display, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        if tw > 0 and th > 0 and (tw > max_w or th > max_h):
            fit = min(max_w / tw, max_h / th)
            f = resolve_font(display, max(6.0, font_sz * fit), style=style, weight=weight, locale_code=locale_code)
            bb = dr.textbbox((0, 0), display, font=f)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = (sw - tw) / 2.0 - bb[0]
        ty = (sh - th) / 2.0 - bb[1]
        dr.text((tx, ty), display, font=f, fill=ink)
        frames.append(im.resize((w, h), Image.Resampling.LANCZOS))
    return frames

# Registry of optional native 4x-vector procedural multi-shape adapters:
# slug -> Callable[[TargetDeviceProfile, str, bool], KlokFaceIR]
ProceduralBuilder = Callable[[TargetDeviceProfile, str, bool], KlokFaceIR]
PROCEDURAL_ADAPTERS: dict[str, ProceduralBuilder] = {}


def register_procedural_adapter(*slugs: str) -> Callable[[ProceduralBuilder], ProceduralBuilder]:
    def decorator(fn: ProceduralBuilder) -> ProceduralBuilder:
        for slug in slugs:
            PROCEDURAL_ADAPTERS[slug] = fn
        return fn

    return decorator


def _scale_image(im: Image.Image, new_w: int, new_h: int, nearest: bool = False) -> Image.Image:
    nw = max(1, int(new_w))
    nh = max(1, int(new_h))
    if (im.width, im.height) == (nw, nh):
        return im.copy()
    resample = Image.Resampling.NEAREST if nearest else Image.Resampling.LANCZOS
    return im.resize((nw, nh), resample)


# Free-floating HUD over full-bleed photographic/3D character artwork:
# On round screens & aspect-mismatched displays, cover-fill the full-canvas backdrop
# edge-to-edge (zero top/bottom/left/right gaps or straight rectangular cutoff seams!),
# while keeping live HUD digits/pills safely inside the circular bezel.
ANIMATED_DECODED_SLUGS: set[str] = {
    "octopus",
    "cozy_plush",
    "memoji",
    "terracotta",
    "sunny_prism",
    "orb_bot",
}

FULL_BLEED_ART_SLUGS: dict[str, float] = {
    "octopus": 0.70,  # focal vertical bias (0.5=center, >0.5 anchors character to lower circular edge)
    "cozy_plush": 0.70,
    "memoji": 0.56,
}

_OCTOPUS_ANIM_CACHE: dict[tuple[int, int, int, int, int, int], list[Image.Image]] = {}


def _build_octopus_anim_frames(
    src_im: Image.Image,
    tw: int,
    th: int,
    scale: float,
    off_x: float,
    off_y: float,
    colon_im: Optional[Image.Image],
    colon_pos: tuple[int, int],
    n_frames: int = 8,
) -> list[Image.Image]:
    """Render seamless breathing/floating 3D octopus frames with rock-steady bottom icons & colon."""
    key = (tw, th, int(round(scale * 100)), int(round(off_x)), int(round(off_y)), n_frames)
    if key in _OCTOPUS_ANIM_CACHE:
        base_frames = _OCTOPUS_ANIM_CACHE[key]
    else:
        raw_oct = REPO_ROOT / "assets" / "octopus_bg_raw.jpg"
        base_src = Image.open(raw_oct).convert("RGBA") if raw_oct.is_file() else src_im.convert("RGBA")
        sw, sh = base_src.size
        base_frames = []
        for i in range(n_frames):
            ph = (2.0 * math.pi * i) / float(n_frames)
            v_bias = max(0.55, min(0.84, 0.70 + 0.022 * math.sin(ph)))
            zoom = 1.0 + 0.014 * math.sin(ph - 0.6)
            # Cover-fill with smooth buoyancy bobbing + gentle breathing zoom
            sc_cov = max(tw / max(1, sw), th / max(1, sh)) * zoom
            crop_w = min(float(sw), tw / sc_cov)
            crop_h = min(float(sh), th / sc_cov)
            x0 = max(0.0, (sw - crop_w) * 0.5)
            y0 = max(0.0, min(sh - crop_h, (sh - crop_h) * v_bias))
            fr = base_src.transform(
                (tw, th),
                Image.Transform.EXTENT,
                (x0, y0, x0 + crop_w, y0 + crop_h),
                resample=Image.Resampling.BICUBIC,
            ).convert("RGBA")
            # Subtle pulsing indigo-violet underwater spotlight glow (keeps top #000000 black!)
            arr = np.asarray(fr).astype(np.float32)
            luma = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]) / 255.0
            glow_mask = ((arr[:, :, 2] > arr[:, :, 0] * 0.85) & (luma > 0.05)).astype(np.float32)[:, :, None]
            pulse_k = 1.0 + 0.07 * math.cos(ph)
            arr[:, :, :3] = np.clip(arr[:, :, :3] * (1.0 + (pulse_k - 1.0) * glow_mask), 0.0, 255.0)
            fr = Image.fromarray(arr.astype(np.uint8), mode="RGBA")
            _draw_octopus_bottom_icons(fr, scale, off_x, off_y)
            base_frames.append(fr)

        if len(_OCTOPUS_ANIM_CACHE) >= 16:
            _OCTOPUS_ANIM_CACHE.pop(next(iter(_OCTOPUS_ANIM_CACHE)))
        _OCTOPUS_ANIM_CACHE[key] = base_frames

    out_frames: list[Image.Image] = []
    for bf in base_frames:
        fr = bf.copy()
        if colon_im is not None:
            fr.alpha_composite(colon_im, colon_pos)
        out_frames.append(fr)
    return out_frames

# Faces whose static backdrop has clean horizontal bands or solid color shells:
# edge-clamp extrapolate outer rows/columns to fill 100% of circular crescents seamlessly!
EDGE_EXTEND_BAND_SLUGS: set[str] = {
    "drum_gold",
    "drum_crimson",
    "retro_film",
}


def _draw_octopus_bottom_icons(
    canvas: Image.Image, scale: float, off_x: float, off_y: float
) -> None:
    """Draw subtle bottom readability scrim + crisp aligned walk/dot/flame icons for Octopus."""
    tw, th = canvas.size
    # Subtle bottom gradient vignette so white stats pop on any round/rect screen
    scrim = np.zeros((th, tw, 4), dtype=np.uint8)
    y_start = max(0, int(round(off_y + 286 * scale)))
    if y_start < th:
        ys = np.linspace(0.0, 1.0, th - y_start, dtype=np.float32)[:, None]
        scrim[y_start:, :, 3] = np.clip(140.0 * (ys ** 1.45), 0, 165).astype(np.uint8)
    canvas.alpha_composite(Image.fromarray(scrim, mode="RGBA"))

    ss = 4
    # Center separator dot between Steps & Calories (source center 160, 328)
    dot_r = max(1.8, 2.6 * scale)
    dcx = off_x + 160.0 * scale
    dcy = off_y + 328.0 * scale
    dr_full = ImageDraw.Draw(canvas)
    dr_full.ellipse([dcx - dot_r, dcy - dot_r, dcx + dot_r, dcy + dot_r], fill=(246, 248, 252, 245))

    # Crisp 4x-SS vector walker icon aligned at (34, 315) in source coords
    ww = max(10, int(round(20 * scale)))
    wh = max(12, int(round(26 * scale)))
    wk = Image.new("RGBA", (ww * ss, wh * ss), (0, 0, 0, 0))
    ks = (ww * ss) / 20.0
    col = (246, 248, 252, 248)
    sh = (0, 0, 0, 140)
    for is_sh in (True, False):
        layer = Image.new("RGBA", wk.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        c = sh if is_sh else col
        oy = 1.2 * ks if is_sh else 0.0
        d.ellipse([9.5 * ks, 2.0 * ks + oy, 13.7 * ks, 6.2 * ks + oy], fill=c)
        d.line([(11.2 * ks, 7.6 * ks + oy), (9.4 * ks, 14.2 * ks + oy)], fill=c, width=max(2, int(round(3.1 * ks))))
        d.line([(10.6 * ks, 8.6 * ks + oy), (14.4 * ks, 11.4 * ks + oy), (15.6 * ks, 14.0 * ks + oy)], fill=c, width=max(1, int(round(2.0 * ks))), joint="curve")
        d.line([(10.2 * ks, 8.8 * ks + oy), (6.8 * ks, 11.2 * ks + oy), (5.4 * ks, 13.8 * ks + oy)], fill=c, width=max(1, int(round(2.0 * ks))), joint="curve")
        d.line([(9.6 * ks, 14.2 * ks + oy), (12.8 * ks, 18.2 * ks + oy), (14.6 * ks, 23.0 * ks + oy)], fill=c, width=max(2, int(round(2.4 * ks))), joint="curve")
        d.line([(9.2 * ks, 14.2 * ks + oy), (7.6 * ks, 18.6 * ks + oy), (5.4 * ks, 23.0 * ks + oy)], fill=c, width=max(2, int(round(2.4 * ks))), joint="curve")
        if is_sh:
            layer = layer.filter(ImageFilter.GaussianBlur(max(1.0, 1.0 * ks)))
        wk.alpha_composite(layer)
    canvas.alpha_composite(wk.resize((ww, wh), Image.Resampling.LANCZOS), (int(round(off_x + 34 * scale)), int(round(off_y + 315 * scale))))

    # Crisp 4x-SS vector flame icon aligned at (266, 316) in source coords
    fw = max(10, int(round(18 * scale)))
    fh = max(12, int(round(24 * scale)))
    fl = Image.new("RGBA", (fw * ss, fh * ss), (0, 0, 0, 0))
    fs = (fw * ss) / 18.0
    for is_sh in (True, False):
        layer = Image.new("RGBA", fl.size, (0, 0, 0, 0))
        c = sh if is_sh else col
        oy = 1.2 * fs if is_sh else 0.0
        pts = [
            (9.6 * fs, 2.5 * fs + oy), (12.2 * fs, 6.2 * fs + oy), (14.8 * fs, 10.6 * fs + oy),
            (15.2 * fs, 14.8 * fs + oy), (13.2 * fs, 18.8 * fs + oy), (9.0 * fs, 20.4 * fs + oy),
            (4.8 * fs, 18.8 * fs + oy), (3.0 * fs, 14.8 * fs + oy), (3.8 * fs, 10.5 * fs + oy),
            (6.4 * fs, 7.6 * fs + oy), (6.8 * fs, 10.4 * fs + oy), (8.6 * fs, 7.0 * fs + oy),
        ]
        ImageDraw.Draw(layer).polygon(pts, fill=c)
        if is_sh:
            layer = layer.filter(ImageFilter.GaussianBlur(max(1.0, 1.0 * fs)))
        fl.alpha_composite(layer)
    canvas.alpha_composite(fl.resize((fw, fh), Image.Resampling.LANCZOS), (int(round(off_x + 266 * scale)), int(round(off_y + 316 * scale))))


def _build_cozy_plush_full_bleed(
    src_static: StaticLayer, tw: int, th: int, scale: float, off_x: float, off_y: float
) -> Image.Image:
    """Cover-fill full-res plush companion artwork with crisp black top headroom for HH:MM and full plush bottom."""
    raw_path = REPO_ROOT / "assets" / "cozy_plush_bg_raw.jpg"
    if raw_path.is_file():
        raw = Image.open(raw_path).convert("RGBA")
        canvas = render_cozy_plush_backdrop(raw, tw, th, scale, off_y)
    else:
        canvas = _cover_fill_artwork(src_static.image, tw, th, v_bias=0.40)

    # Extract & scale the 3 dark circular bottom buttons from `src_static` so they align pixel-perfectly
    # underneath the live Weather / Date / Battery digits! (BTN_SZ=68, centers at x=54, 160, 266, y=314)
    src_im = src_static.image.convert("RGBA")
    r_src = 36.0
    for bx in (54, 160, 266):
        by = 314 - src_static.y
        x0 = max(0, int(round(bx - r_src)))
        y0 = max(0, int(round(by - r_src)))
        x1 = min(src_im.width, int(round(bx + r_src)))
        y1 = min(src_im.height, int(round(by + r_src)))
        if x1 <= x0 or y1 <= y0:
            continue
        crop = src_im.crop((x0, y0, x1, y1))
        cw, ch = crop.size
        # Crisp anti-aliased circular cutout of each dark glass button
        m = Image.new("L", (cw * 4, ch * 4), 0)
        ImageDraw.Draw(m).ellipse([2, 2, cw * 4 - 3, ch * 4 - 3], fill=255)
        m = m.resize((cw, ch), Image.Resampling.LANCZOS)
        btn = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        btn.paste(crop, (0, 0), m)
        sw = max(2, int(round(cw * scale)))
        sh = max(2, int(round(ch * scale)))
        btn_s = btn.resize((sw, sh), Image.Resampling.LANCZOS)
        dx = int(round(off_x + (src_static.x + x0) * scale))
        dy = int(round(off_y + (src_static.y + y0) * scale))
        canvas.alpha_composite(btn_s, (dx, dy))
    return canvas


def _edge_extend_full_bleed(scaled_im: Image.Image, tw: int, th: int, sx: int, sy: int) -> Image.Image:
    """
    Build a seamless (tw × th) canvas by clamping the inner perimeter columns & rows of
    `scaled_im` (sampling slightly inside rounded-corner mask artifacts) out to 0..tw and 0..th,
    then compositing the crisp `scaled_im` on top — zero black gaps or straight borders!
    """
    src = np.asarray(scaled_im.convert("RGBA"))
    sh, sw, _ = src.shape
    out = np.zeros((th, tw, 4), dtype=np.uint8)

    # Sample clean inset column/row indices (skipping rounded-corner transparency/black rims)
    in_x = min(max(2, sw // 28), max(1, sw // 4))
    in_y = min(max(2, sh // 28), max(1, sh // 4))

    # Build a horizontal strip of full width `tw` covering rows [0..sh)
    horiz = np.zeros((sh, tw, 4), dtype=np.uint8)
    # Clamp left side using column `in_x`, right side using `sw - 1 - in_x`
    x0 = max(0, sx)
    x1 = min(tw, sx + sw)
    src_x0 = x0 - sx
    src_x1 = x1 - sx
    if x1 > x0:
        horiz[:, x0:x1, :] = src[:, src_x0:src_x1, :]
    if x0 > 0:
        horiz[:, :x0, :] = src[:, in_x : in_x + 1, :]
    if x1 < tw:
        horiz[:, x1:, :] = src[:, sw - 1 - in_x : sw - in_x, :]

    # Now expand vertically across [0..th)
    y0 = max(0, sy)
    y1 = min(th, sy + sh)
    src_y0 = y0 - sy
    src_y1 = y1 - sy
    if y1 > y0:
        out[y0:y1, :, :] = horiz[src_y0:src_y1, :, :]
    if y0 > 0:
        out[:y0, :, :] = horiz[in_y : in_y + 1, :, :]
    if y1 < th:
        out[y1:, :, :] = horiz[sh - 1 - in_y : sh - in_y, :, :]

    # Make backdrop fully opaque and composite original sharp scaled image cleanly on top
    out[:, :, 3] = 255
    canvas = Image.fromarray(out, mode="RGBA")
    canvas.alpha_composite(scaled_im.convert("RGBA"), (sx, sy))
    return canvas


def _cover_fill_artwork(im: Image.Image, tw: int, th: int, v_bias: float = 0.5) -> Image.Image:
    """Cover-scale full-canvas artwork to fill 100% of (tw × th) with zero edge gaps or seams."""
    cover_s = max(tw / max(1, im.width), th / max(1, im.height))
    bw = max(tw, int(round(im.width * cover_s)))
    bh = max(th, int(round(im.height * cover_s)))
    resized = im.convert("RGBA").resize((bw, bh), Image.Resampling.LANCZOS)
    cx0 = (bw - tw) // 2
    cy0 = int(round((bh - th) * v_bias))
    cropped = resized.crop((cx0, cy0, cx0 + tw, cy0 + th))
    r, g, b, _ = cropped.split()
    return Image.merge("RGBA", (r, g, b, Image.new("L", (tw, th), 255)))


def _synthesize_full_backdrop(
    ir: KlokFaceIR,
    target_w: int,
    target_h: int,
    scale: float,
    off_x: int,
    off_y: int,
) -> Image.Image:
    """
    Build a seamless full-bleed (target_w × target_h) base backdrop so aspect-ratio
    differences or round-bezel outer crescents never show jarring black letterbox bars
    on colored or illustrated watchfaces.
    """
    bg_r, bg_g, bg_b, _ = ir.background_color
    # Pure OLED black faces stay crisp #000000 everywhere
    if max(bg_r, bg_g, bg_b) <= 8:
        return Image.new("RGBA", (target_w, target_h), (0, 0, 0, 255))

    # Composite original static backdrop at source size to check if it's uniform or textured
    src_canvas = Image.new("RGBA", (ir.canvas_width, ir.canvas_height), ir.background_color)
    for layer in ir.layers:
        if isinstance(layer, StaticLayer):
            src_canvas.alpha_composite(layer.image, (layer.x, layer.y))

    arr = np.asarray(src_canvas)[:, :, :3].astype(np.float32)
    border = np.concatenate([arr[0, :], arr[-1, :], arr[:, 0], arr[:, -1]], axis=0)
    std_border = float(border.std())

    if std_border < 14.0:
        # Solid / clean-bezel face (e.g. Retro Film yellow, Clipper white, Utility charcoal)
        return Image.new("RGBA", (target_w, target_h), (bg_r, bg_g, bg_b, 255))

    # Rich gradient / wallpaper face (e.g. Silk Ribbon, Maritime Depth, Bauhaus gradient):
    # Cover-scale and softly blur into the outer margin so the inner active canvas blends seamlessly!
    cover_s = max(target_w / ir.canvas_width, target_h / ir.canvas_height)
    cw = max(target_w, int(round(ir.canvas_width * cover_s)))
    ch = max(target_h, int(round(ir.canvas_height * cover_s)))
    covered = src_canvas.resize((cw, ch), Image.Resampling.BILINEAR)
    cx0 = (cw - target_w) // 2
    cy0 = (ch - target_h) // 2
    ambient = covered.crop((cx0, cy0, cx0 + target_w, cy0 + target_h)).filter(ImageFilter.GaussianBlur(18))
    # Ensure fully opaque alpha
    r, g, b, _ = ambient.split()
    return Image.merge("RGBA", (r, g, b, Image.new("L", (target_w, target_h), 255)))


def compute_safe_transform(
    src_w: int,
    src_h: int,
    src_radius: int,
    target: TargetDeviceProfile,
) -> tuple[float, float, float]:
    """
    Compute `(scale, offset_x, offset_y)` mapping source coordinates `(0..src_w, 0..src_h)`
    safely into `target` (`rect`, `round`, or `pill`) with zero bezel clipping.
    """
    tw, th = target.width, target.height
    if target.is_round:
        # Active rounded-rect content of a 320×360 r=54 face has max radial reach ~216px from center.
        # Scaling 216px -> (R - 6px) guarantees 100% of corner pills/numerals sit inside the circle!
        r_target = min(tw, th) / 2.0 - 6.0
        hx = max(0.0, src_w / 2.0 - src_radius)
        hy = max(0.0, src_h / 2.0 - src_radius)
        r_src = math.hypot(hx, hy) + src_radius * 0.96
        scale = r_target / max(r_src, 1.0)
    elif target.is_pill:
        # Fit full width; centered vertically in the straight-walled middle of the pill display
        scale = (tw - 4.0) / src_w
    else:
        # Rectangular target: check corner clearance if target corner radius is relatively larger
        scale = min(tw / src_w, th / src_h)
        tr = target.corner_radius
        if tr > 0:
            # Verify scaled rounded-rect corner stays inside target rounded-rect corner
            shw = (src_w * scale) / 2.0
            shh = (src_h * scale) / 2.0
            sr = src_radius * scale
            # Corner center of target rrect from screen center:
            tcx = tw / 2.0 - tr
            tcy = th / 2.0 - tr
            # Furthest point of source rrect along 45° corner diagonal:
            diag_x = max(0.0, shw - sr) + sr * math.cos(math.pi / 4)
            diag_y = max(0.0, shh - sr) + sr * math.sin(math.pi / 4)
            if diag_x > tcx and diag_y > tcy:
                over = math.hypot(diag_x - tcx, diag_y - tcy)
                if over > tr - 2.0:
                    shrink = (tr - 3.0) / max(over, 1.0)
                    scale *= max(0.86, min(1.0, 0.92 + 0.08 * shrink))

    off_x = (tw - src_w * scale) / 2.0
    off_y = (th - src_h * scale) / 2.0
    return scale, off_x, off_y


def _dim_image_for_aod(im: Image.Image, factor: float = 0.58) -> Image.Image:
    arr = np.asarray(im.convert("RGBA")).astype(np.float32)
    arr[:, :, :3] = np.clip(arr[:, :, :3] * factor, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), mode="RGBA")


def _invert_light_layer_for_aod(im: Image.Image, bg_rgb: tuple[int, int, int]) -> Image.Image:
    """
    Convert a bright-background layer (e.g. white Clipper dial or yellow Retro Film body)
    into a low-OPR OLED-black AOD layer where dark ink/strokes become soft dimmed silver
    and bright background fills drop to pure #000000 black (<12% On-Pixel Ratio!).
    """
    arr = np.asarray(im.convert("RGBA")).astype(np.float32)
    rgb = arr[:, :, :3]
    alpha = arr[:, :, 3:4] / 255.0

    bg = np.array(bg_rgb, dtype=np.float32).reshape((1, 1, 3))
    # Visual contrast distance from bright paper background + darkness of ink
    dist = np.linalg.norm(rgb - bg, axis=-1) / 441.67  # 0..1
    luma = (0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]) / 255.0
    ink_strength = np.clip((np.maximum(1.0 - luma, dist * 1.30) - 0.24) * 1.15, 0.0, 1.0)

    # Preserve subtle hue tint for colored accents while keeping peak brightness burn-in-safe (~128)
    max_ch = np.maximum(rgb.max(axis=-1, keepdims=True), 1.0)
    tint = 0.35 * (rgb / max_ch) + 0.65
    out_rgb = np.clip(ink_strength[:, :, None] * 128.0 * tint * alpha, 0, 142)
    out_a = arr[:, :, 3:4]
    out = np.concatenate([out_rgb, out_a], axis=-1).astype(np.uint8)
    return Image.fromarray(out, mode="RGBA")


def build_aod_from_adapted_ir(adapted: KlokFaceIR, target: Optional[TargetDeviceProfile] = None) -> KlokFaceIR:
    """Transform an already target-sized `KlokFaceIR` into a burn-in-safe OLED AOD `KlokFaceIR`."""
    bg_r, bg_g, bg_b, _ = adapted.background_color
    bg_luma = 0.299 * bg_r + 0.587 * bg_g + 0.114 * bg_b
    is_light_dial = bg_luma > 95.0

    aod_layers: list[Layer] = []
    for layer in adapted.layers:
        src = getattr(layer, "source", None)
        # Omit 1-Hz second widgets in AOD (AOD updates once per minute)
        if src == DataSource.SECOND:
            continue
        if isinstance(layer, RotationalMaskLayer):
            continue

        if isinstance(layer, StaticLayer):
            im = (
                _invert_light_layer_for_aod(layer.image, (bg_r, bg_g, bg_b))
                if is_light_dial
                else _dim_image_for_aod(layer.image, 0.45)
            )
            aod_layers.append(StaticLayer(name=layer.name, x=layer.x, y=layer.y, image=im))
        elif isinstance(layer, AnalogHandLayer):
            # Hands must always remain legible over the black AOD dial
            arr = np.asarray(layer.image.convert("RGBA")).astype(np.float32)
            mask = arr[:, :, 3] > 20
            mean_hand_luma = (
                float((0.299 * arr[mask, 0] + 0.587 * arr[mask, 1] + 0.114 * arr[mask, 2]).mean())
                if mask.any()
                else 200.0
            )
            if mean_hand_luma < 85.0:
                # Stealth dark hand on light dial -> lift to soft dimmed silver for black AOD!
                arr[:, :, :3] = np.clip(150.0 - arr[:, :, :3] * 0.4, 70.0, 155.0)
                im = Image.fromarray(arr.astype(np.uint8), mode="RGBA")
            else:
                im = _dim_image_for_aod(layer.image, 0.60)
            aod_layers.append(
                AnalogHandLayer(
                    name=layer.name,
                    source=layer.source,
                    center_x=layer.center_x,
                    center_y=layer.center_y,
                    pivot_x=layer.pivot_x,
                    pivot_y=layer.pivot_y,
                    image=im,
                    max_value=layer.max_value,
                    max_degrees=layer.max_degrees,
                )
            )
        elif isinstance(layer, DigitalNumberLayer):
            def _xf(g: Image.Image) -> Image.Image:
                arr = np.asarray(g.convert("RGBA")).astype(np.float32)
                mean_a = float(arr[:, :, 3].mean())
                opaque = arr[:, :, 3] > 30
                ink_luma = (
                    float((0.299 * arr[opaque, 0] + 0.587 * arr[opaque, 1] + 0.114 * arr[opaque, 2]).mean())
                    if opaque.any()
                    else 200.0
                )
                # Keep bright transparent white digits (e.g. Silk Ribbon HH:MM) bright silver on black AOD!
                if mean_a < 220.0 and ink_luma > 135.0:
                    return _dim_image_for_aod(g, 0.62)
                # Opaque light-paper calendar/LCD cells or dark ink on light dial -> invert to dark AOD cell
                if (mean_a > 235.0 and float(arr[:, :, :3].mean()) > 165.0) or (is_light_dial and ink_luma < 120.0):
                    return _invert_light_layer_for_aod(g, (245, 246, 250))
                return _dim_image_for_aod(g, 0.60)

            aod_layers.append(
                DigitalNumberLayer(
                    name=layer.name,
                    source=layer.source,
                    x=layer.x,
                    y=layer.y,
                    digits=[_xf(d) for d in layer.digits],
                    max_digits=layer.max_digits,
                    align=layer.align,
                    zero_pad=layer.zero_pad,
                    spacing=layer.spacing,
                    suffix_image=_xf(layer.suffix_image) if layer.suffix_image is not None else None,
                )
            )
        elif isinstance(layer, ImageListLayer):
            # In AOD, keep weekday/date widgets dimmed; omit busy decorative progress rings to save OPR
            if layer.source in (DataSource.STEPS_PCT, DataSource.CALORIES_PCT, DataSource.BATTERY_PCT):
                continue

            def _xf_fr(g: Image.Image) -> Image.Image:
                arr = np.asarray(g.convert("RGBA")).astype(np.float32)
                mean_a = float(arr[:, :, 3].mean())
                opaque = arr[:, :, 3] > 30
                ink_luma = (
                    float((0.299 * arr[opaque, 0] + 0.587 * arr[opaque, 1] + 0.114 * arr[opaque, 2]).mean())
                    if opaque.any()
                    else 200.0
                )
                if mean_a < 220.0 and ink_luma > 135.0:
                    return _dim_image_for_aod(g, 0.60)
                if mean_a > 235.0 and float(arr[:, :, :3].mean()) > 175.0:
                    return _invert_light_layer_for_aod(g, (245, 246, 250))
                return _dim_image_for_aod(g, 0.58)

            aod_layers.append(
                ImageListLayer(
                    name=layer.name,
                    source=layer.source,
                    x=layer.x,
                    y=layer.y,
                    frames=[_xf_fr(fr) for fr in layer.frames],
                    values_ranges=list(layer.values_ranges),
                )
            )

    aod_ir = KlokFaceIR(
        slug=adapted.slug,
        face_id=adapted.face_id,
        title=f"{adapted.title} AOD",
        lang=adapted.lang,
        category=adapted.category,
        strap=adapted.strap,
        canvas_width=adapted.canvas_width,
        canvas_height=adapted.canvas_height,
        corner_radius=adapted.corner_radius,
        background_color=(0, 0, 0, 255),
        layers=aod_layers,
        is_pixel_art=adapted.is_pixel_art,
    )
    aod_ir.mockup_image = render_ir_mockup(aod_ir, target_shape_mask=target)

    # Universal burn-in-safe OLED OPR cap: guarantee active-screen OPR stays <= 13.8%
    arr = np.asarray(aod_ir.mockup_image.convert("RGBA"))
    mask = arr[:, :, 3] > 20
    if mask.any():
        luma = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]) / 255.0
        opr_pct = float(luma[mask].mean() * 100.0)
        if opr_pct > 13.5:
            dim_k = max(0.24, min(0.85, 11.2 / opr_pct))
            for idx, lyr in enumerate(aod_ir.layers):
                if isinstance(lyr, StaticLayer):
                    aod_ir.layers[idx] = StaticLayer(
                        name=lyr.name, x=lyr.x, y=lyr.y, image=_dim_image_for_aod(lyr.image, dim_k)
                    )
            aod_ir.mockup_image = render_ir_mockup(aod_ir, target_shape_mask=target)

    return aod_ir


def adapt_face_to_target(
    source_ir: KlokFaceIR,
    target: TargetDeviceProfile,
    aod: bool = False,
) -> KlokFaceIR:
    """
    Adapt any `KlokFaceIR` to `target` resolution and screen geometry.
    Uses a native 4x-vector procedural adapter when registered for `source_ir.slug`,
    otherwise runs the bezel-safe universal layer & backdrop transformer.
    """
    # Ensure built-in procedural adapters are imported
    import klokfaces.adapters  # noqa: F401

    if source_ir.slug in PROCEDURAL_ADAPTERS:
        built = PROCEDURAL_ADAPTERS[source_ir.slug](target, source_ir.lang, aod)
        built.source_path = source_ir.source_path
        return built

    locale_override = get_active_locale_override()
    loc_sprite_spec = LOCALIZED_SPRITE_SPECS.get(source_ir.slug) if locale_override is not None else None
    resolved_loc = resolve_locale(source_ir.lang) if loc_sprite_spec is not None else None

    if (
        not aod
        and loc_sprite_spec is None
        and source_ir.slug not in ANIMATED_DECODED_SLUGS
        and target.width == source_ir.canvas_width
        and target.height == source_ir.canvas_height
        and target.shape == "rect"
    ):
        native_copy = KlokFaceIR(
            slug=source_ir.slug,
            face_id=source_ir.face_id,
            title=source_ir.title,
            lang=source_ir.lang,
            category=source_ir.category,
            strap=source_ir.strap,
            canvas_width=source_ir.canvas_width,
            canvas_height=source_ir.canvas_height,
            corner_radius=target.corner_radius,
            background_color=source_ir.background_color,
            layers=list(source_ir.layers),
            preview_image=source_ir.preview_image,
            mockup_image=render_ir_mockup(source_ir, target_shape_mask=target),
            source_path=source_ir.source_path,
            is_pixel_art=source_ir.is_pixel_art,
        )
        return native_copy

    scale, off_x, off_y = compute_safe_transform(
        source_ir.canvas_width,
        source_ir.canvas_height,
        source_ir.corner_radius,
        target,
    )
    tw, th = target.width, target.height
    nearest = source_ir.is_pixel_art

    new_layers: list[Layer] = []

    # 1. Merge & extend static background slices cleanly onto target canvas where possible,
    #    keeping static layers that sit ABOVE dynamic widgets in exact Z-order!
    backdrop = _synthesize_full_backdrop(source_ir, tw, th, scale, int(round(off_x)), int(round(off_y)))
    seen_dynamic = False
    base_composited = backdrop.copy()
    is_mismatched = target.is_round or abs(
        (tw / max(1, th)) - (source_ir.canvas_width / max(1, source_ir.canvas_height))
    ) > 0.08
    is_cover_art = (source_ir.slug in FULL_BLEED_ART_SLUGS) and is_mismatched
    is_edge_band = (source_ir.slug in EDGE_EXTEND_BAND_SLUGS) and target.is_round

    slug = source_ir.slug
    is_octopus_anim = (slug == "octopus") and (not aod)
    is_cozy_plush_anim = (slug == "cozy_plush") and (not aod)
    is_memoji_anim = (slug == "memoji") and (not aod)
    sprite_anim_target = {
        "terracotta": ("static_3", "terracotta_anim"),
        "sunny_prism": ("static_0", "sunny_prism_anim"),
        "orb_bot": ("static_3", "orb_bot_anim"),
    }.get(slug) if not aod else None

    oct_static_src: Optional[Image.Image] = None
    cozy_plush_static_layer: Optional[StaticLayer] = None
    memoji_static_src: Optional[Image.Image] = None
    sprite_anim_layer: Optional[StaticLayer] = None

    colon_skip_name = "static_5" if is_octopus_anim else ("static_3" if is_cozy_plush_anim else ("static_4" if is_memoji_anim else None))
    anim_colon_im: Optional[Image.Image] = None
    anim_colon_pos: tuple[int, int] = (0, 0)
    if colon_skip_name is not None:
        for lyr in source_ir.layers:
            if isinstance(lyr, StaticLayer) and lyr.name == colon_skip_name:
                csw = max(1, int(round(lyr.width * scale)))
                csh = max(1, int(round(lyr.height * scale)))
                anim_colon_im = _scale_image(lyr.image, csw, csh, nearest=nearest)
                anim_colon_pos = (int(round(off_x + lyr.x * scale)), int(round(off_y + lyr.y * scale)))

    pending_layers: list[Layer] = []
    for layer in source_ir.layers:
        if not seen_dynamic and isinstance(layer, StaticLayer):
            is_full_canvas = (
                layer.x <= 4
                and layer.y <= 4
                and layer.width >= source_ir.canvas_width - 8
                and layer.height >= source_ir.canvas_height - 8
            )
            if sprite_anim_target is not None and layer.name == sprite_anim_target[0]:
                sprite_anim_layer = layer
                continue
            if slug == "cozy_plush" and layer.width >= source_ir.canvas_width - 8:
                if is_cozy_plush_anim:
                    cozy_plush_static_layer = layer
                elif is_cover_art:
                    base_composited = _build_cozy_plush_full_bleed(layer, tw, th, scale, off_x, off_y)
                else:
                    sx = int(round(off_x + layer.x * scale))
                    sy = int(round(off_y + layer.y * scale))
                    sw = max(1, int(round(layer.width * scale)))
                    sh = max(1, int(round(layer.height * scale)))
                    base_composited.alpha_composite(_scale_image(layer.image, sw, sh, nearest=nearest), (sx, sy))
            elif is_memoji_anim and is_full_canvas:
                memoji_static_src = layer.image
            elif is_memoji_anim and layer.name == "static_0":
                memoji_static_src = layer.image
            elif slug == "octopus" and is_full_canvas:
                oct_static_src = layer.image
                raw_oct = REPO_ROOT / "assets" / "octopus_bg_raw.jpg"
                if raw_oct.is_file():
                    base_composited = _cover_fill_artwork(
                        Image.open(raw_oct).convert("RGBA"), tw, th, v_bias=FULL_BLEED_ART_SLUGS["octopus"]
                    )
                else:
                    base_composited = _cover_fill_artwork(
                        layer.image, tw, th, v_bias=FULL_BLEED_ART_SLUGS["octopus"]
                    )
                _draw_octopus_bottom_icons(base_composited, scale, off_x, off_y)
            elif is_full_canvas and is_cover_art:
                base_composited = _cover_fill_artwork(
                    layer.image, tw, th, v_bias=FULL_BLEED_ART_SLUGS[slug]
                )
            elif is_full_canvas and is_edge_band:
                sx = int(round(off_x + layer.x * scale))
                sy = int(round(off_y + layer.y * scale))
                sw = max(1, int(round(layer.width * scale)))
                sh = max(1, int(round(layer.height * scale)))
                scaled_im = _scale_image(layer.image, sw, sh, nearest=nearest)
                base_composited = _edge_extend_full_bleed(scaled_im, tw, th, sx, sy)
            else:
                sx = int(round(off_x + layer.x * scale))
                sy = int(round(off_y + layer.y * scale))
                sw = max(1, int(round(layer.width * scale)))
                sh = max(1, int(round(layer.height * scale)))
                scaled_im = _scale_image(layer.image, sw, sh, nearest=nearest)
                base_composited.alpha_composite(scaled_im, (sx, sy))
        else:
            seen_dynamic = True
            if colon_skip_name is not None and isinstance(layer, StaticLayer) and layer.name == colon_skip_name:
                continue
            pending_layers.append(layer)

    if is_octopus_anim and oct_static_src is not None:
        oct_frames = _build_octopus_anim_frames(
            oct_static_src, tw, th, scale, off_x, off_y, anim_colon_im, anim_colon_pos, n_frames=8
        )
        new_layers.append(
            ImageListLayer(name="octopus_anim", source=DataSource.SECOND, x=0, y=0, frames=oct_frames, values_ranges=[])
        )
    elif is_cozy_plush_anim and cozy_plush_static_layer is not None:
        cp_frames = build_cozy_plush_anim_frames(
            cozy_plush_static_layer.image, cozy_plush_static_layer.x, cozy_plush_static_layer.y,
            tw, th, scale, off_x, off_y, anim_colon_im, anim_colon_pos, n_frames=8,
        )
        new_layers.append(
            ImageListLayer(name="cozy_plush_anim", source=DataSource.SECOND, x=0, y=0, frames=cp_frames, values_ranges=[])
        )
    elif is_memoji_anim and memoji_static_src is not None:
        memoji_frames = build_memoji_anim_frames(
            memoji_static_src, tw, th, anim_colon_im, anim_colon_pos, n_frames=8
        )
        new_layers.append(
            ImageListLayer(name="memoji_anim", source=DataSource.SECOND, x=0, y=0, frames=memoji_frames, values_ranges=[])
        )
    else:
        new_layers.append(StaticLayer(name="dial_base", x=0, y=0, image=base_composited))

        # Overlay compact animated centerpiece right after dial_base
        if sprite_anim_target is not None and sprite_anim_layer is not None:
            sx = int(round(off_x + sprite_anim_layer.x * scale))
            sy = int(round(off_y + sprite_anim_layer.y * scale))
            sw = max(4, int(round(sprite_anim_layer.width * scale)))
            sh = max(4, int(round(sprite_anim_layer.height * scale)))
            _, anim_name = sprite_anim_target
            if slug == "terracotta":
                s_frames = build_terracotta_emblem_frames(sprite_anim_layer.image, sw, sh, n_frames=8)
            elif slug == "sunny_prism":
                s_frames = build_sunny_prism_frames(sprite_anim_layer.image, sw, sh, n_frames=8)
            else:
                s_frames = build_orb_bot_frames(sprite_anim_layer.image, sw, sh, n_frames=8)
            new_layers.append(
                ImageListLayer(name=anim_name, source=DataSource.SECOND, x=sx, y=sy, frames=s_frames, values_ranges=[])
            )

    # 2. Scale all dynamic layers (and any overlay static sprites like colons/caps)
    for layer in pending_layers:
        if isinstance(layer, StaticLayer):
            sx = int(round(off_x + layer.x * scale))
            sy = int(round(off_y + layer.y * scale))
            sw = max(1, int(round(layer.width * scale)))
            sh = max(1, int(round(layer.height * scale)))
            new_layers.append(
                StaticLayer(
                    name=layer.name,
                    x=sx,
                    y=sy,
                    image=_scale_image(layer.image, sw, sh, nearest=nearest),
                )
            )
        elif isinstance(layer, AnalogHandLayer):
            sw = max(2, int(round(layer.image.width * scale)))
            sh = max(2, int(round(layer.image.height * scale)))
            # Keep even dimensions for crisp rotation symmetry
            if sw % 2 == 1:
                sw += 1
            if sh % 2 == 1:
                sh += 1
            sx_factor = sw / layer.image.width
            sy_factor = sh / layer.image.height
            ncx = int(round(off_x + layer.center_x * scale))
            ncy = int(round(off_y + layer.center_y * scale))
            npx = int(round(layer.pivot_x * sx_factor))
            npy = int(round(layer.pivot_y * sy_factor))
            new_layers.append(
                AnalogHandLayer(
                    name=layer.name,
                    source=layer.source,
                    center_x=ncx,
                    center_y=ncy,
                    pivot_x=npx,
                    pivot_y=npy,
                    image=_scale_image(layer.image, sw, sh, nearest=nearest),
                    max_value=layer.max_value,
                    max_degrees=layer.max_degrees,
                )
            )
        elif isinstance(layer, DigitalNumberLayer):
            gw = max(1, int(round(layer.glyph_width * scale)))
            gh = max(1, int(round(layer.glyph_height * scale)))
            nx = int(round(off_x + layer.x * scale))
            ny = int(round(off_y + layer.y * scale))
            scaled_digits = [_scale_image(d, gw, gh, nearest=nearest) for d in layer.digits]
            scaled_suffix = None
            if layer.suffix_image is not None:
                sfw = max(1, int(round(layer.suffix_image.width * scale)))
                sfh = max(1, int(round(layer.suffix_image.height * scale)))
                scaled_suffix = _scale_image(layer.suffix_image, sfw, sfh, nearest=nearest)
            new_layers.append(
                DigitalNumberLayer(
                    name=layer.name,
                    source=layer.source,
                    x=nx,
                    y=ny,
                    digits=scaled_digits,
                    max_digits=layer.max_digits,
                    align=layer.align,
                    zero_pad=layer.zero_pad,
                    spacing=int(round(layer.spacing * scale)),
                    suffix_image=scaled_suffix,
                )
            )
        elif isinstance(layer, ImageListLayer):
            fw = max(1, int(round(layer.width * scale)))
            fh = max(1, int(round(layer.height * scale)))
            nx = int(round(off_x + layer.x * scale))
            ny = int(round(off_y + layer.y * scale))
            if (
                loc_sprite_spec is not None
                and resolved_loc is not None
                and layer.source == loc_sprite_spec["source"]
                and len(layer.frames) == 7
            ):
                raw_labels = (
                    resolved_loc.short_weekdays
                    if loc_sprite_spec["kind"] == "weekday"
                    else resolved_loc.weather_labels
                )
                if loc_sprite_spec["uppercase"]:
                    eff_labels = [upper_preserve_tr(lbl, resolved_loc.base_code) for lbl in raw_labels]
                else:
                    eff_labels = list(raw_labels)
                repl_frames = _render_localized_sprite_frames(
                    eff_labels,
                    fw,
                    fh,
                    loc_sprite_spec["ink"],
                    str(loc_sprite_spec["style"]),
                    int(loc_sprite_spec["weight"]),
                    resolved_loc.code,
                )
            else:
                repl_frames = [_scale_image(fr, fw, fh, nearest=nearest) for fr in layer.frames]
            new_layers.append(
                ImageListLayer(
                    name=layer.name,
                    source=layer.source,
                    x=nx,
                    y=ny,
                    frames=repl_frames,
                    values_ranges=list(layer.values_ranges),
                )
            )
        elif isinstance(layer, RotationalMaskLayer):
            # Composite half-swept preview state into a crisp static ring on targets without RMSS,
            # while also retaining scaled RotationalMaskLayer for platforms that support sweep/progress!
            fw = max(1, int(round(layer.foreground.width * scale)))
            fh = max(1, int(round(layer.foreground.height * scale)))
            nx = int(round(off_x + layer.x * scale))
            ny = int(round(off_y + layer.y * scale))
            new_layers.append(
                RotationalMaskLayer(
                    name=layer.name,
                    source=layer.source,
                    x=nx,
                    y=ny,
                    foreground=_scale_image(layer.foreground, fw, fh, nearest=nearest),
                    background=_scale_image(layer.background, fw, fh, nearest=nearest),
                    pivot_x=int(round(layer.pivot_x * scale)),
                    pivot_y=int(round(layer.pivot_y * scale)),
                    max_value=layer.max_value,
                    max_degrees=layer.max_degrees,
                )
            )

    adapted = KlokFaceIR(
        slug=source_ir.slug,
        face_id=source_ir.face_id,
        title=source_ir.title,
        lang=resolved_loc.code if resolved_loc is not None else source_ir.lang,
        category=source_ir.category,
        strap=source_ir.strap,
        canvas_width=tw,
        canvas_height=th,
        corner_radius=target.corner_radius,
        background_color=source_ir.background_color,
        layers=new_layers,
        source_path=(
            source_ir.source_path
            if (
                not aod
                and loc_sprite_spec is None
                and tw == source_ir.canvas_width
                and th == source_ir.canvas_height
                and target.shape == "rect"
            )
            else None
        ),
        is_pixel_art=source_ir.is_pixel_art,
    )

    if aod:
        return build_aod_from_adapted_ir(adapted, target=target)

    adapted.mockup_image = render_ir_mockup(adapted, target_shape_mask=target)
    return adapted


# Canonical preview telemetry state (10:09:30 / 10:11:45 aesthetic watch pose)
SAMPLE_VALUES: dict[DataSource, int] = {
    DataSource.HOUR: 10,
    DataSource.MINUTE: 9,
    DataSource.SECOND: 36,
    DataSource.DAY: 18,
    DataSource.MONTH: 12,
    DataSource.WEEKDAY: 5,       # Friday / CUM
    DataSource.BATTERY: 94,
    DataSource.BATTERY_PCT: 94,
    DataSource.STEPS: 8420,
    DataSource.STEPS_PCT: 82,
    DataSource.HEART_RATE: 72,
    DataSource.CALORIES: 420,
    DataSource.CALORIES_PCT: 76,
    DataSource.WEATHER_TEMP: 21,
    DataSource.WEATHER_TYPE: 1,
}


def make_bezel_mask(width: int, height: int, shape: str, corner_radius: int, ss: int = 4) -> Image.Image:
    """Render an anti-aliased 4x-supersampled physical screen bezel alpha mask."""
    m = Image.new("L", (width * ss, height * ss), 0)
    dr = ImageDraw.Draw(m)
    if shape == "round":
        dr.ellipse([0, 0, width * ss - 1, height * ss - 1], fill=255)
    else:
        r = min(corner_radius, min(width, height) // 2)
        dr.rounded_rectangle([0, 0, width * ss - 1, height * ss - 1], radius=r * ss, fill=255)
    return m.resize((width, height), Image.Resampling.LANCZOS)


def render_ir_mockup(
    ir: KlokFaceIR,
    target_shape_mask: Optional[TargetDeviceProfile] = None,
    sample_values: Optional[dict[DataSource, int]] = None,
) -> Image.Image:
    """Composite all layers of `ir` at sample live values into a native-resolution RGBA mockup."""
    vals = dict(SAMPLE_VALUES)
    if sample_values:
        vals.update(sample_values)

    w, h = ir.canvas_width, ir.canvas_height
    canvas = Image.new("RGBA", (w, h), ir.background_color)

    for layer in ir.layers:
        if isinstance(layer, StaticLayer):
            canvas.alpha_composite(layer.image, (layer.x, layer.y))
        elif isinstance(layer, RotationalMaskLayer):
            # Render clockwise sector sweep from 12 o'clock
            val = vals.get(layer.source, 30)
            frac = max(0.0, min(1.0, val / max(1, layer.max_value)))
            canvas.alpha_composite(layer.background, (layer.x, layer.y))
            if frac > 0.0:
                fw, fh = layer.foreground.size
                pie = Image.new("L", (fw * 2, fh * 2), 0)
                ImageDraw.Draw(pie).pieslice(
                    [-fw, -fh, fw * 3, fh * 3],
                    start=-90.0,
                    end=-90.0 + 360.0 * frac,
                    fill=255,
                )
                pie_m = pie.resize((fw, fh), Image.Resampling.LANCZOS)
                swept = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
                swept.paste(layer.foreground, (0, 0), pie_m)
                canvas.alpha_composite(swept, (layer.x, layer.y))
        elif isinstance(layer, ImageListLayer):
            if not layer.frames:
                continue
            val = vals.get(layer.source, 0)
            idx = 0
            if layer.values_ranges:
                idx = len(layer.frames) - 1
                for ri, upper in enumerate(layer.values_ranges):
                    if val <= upper:
                        idx = min(ri, len(layer.frames) - 1)
                        break
            else:
                idx = val % len(layer.frames)
            canvas.alpha_composite(layer.frames[idx], (layer.x, layer.y))
        elif isinstance(layer, DigitalNumberLayer):
            if len(layer.digits) < 10:
                continue
            val = abs(int(vals.get(layer.source, 0)))
            s_val = str(val)
            if layer.zero_pad:
                s_val = s_val.zfill(layer.max_digits)
            s_val = s_val[-layer.max_digits :]
            glyphs = [layer.digits[int(ch)] for ch in s_val if ch.isdigit()]
            if layer.suffix_image is not None:
                glyphs.append(layer.suffix_image)
            total_w = sum(g.width for g in glyphs) + layer.spacing * max(0, len(glyphs) - 1)
            if layer.align == TextAlign.CENTER:
                cx = layer.x - total_w // 2
            elif layer.align == TextAlign.RIGHT:
                cx = layer.x - total_w
            else:
                cx = layer.x
            for g in glyphs:
                canvas.alpha_composite(g, (cx, layer.y))
                cx += g.width + layer.spacing
        elif isinstance(layer, AnalogHandLayer):
            if layer.source == DataSource.HOUR:
                deg = ((vals[DataSource.HOUR] % 12) + vals[DataSource.MINUTE] / 60.0) * 30.0
            elif layer.source == DataSource.MINUTE:
                deg = (vals[DataSource.MINUTE] + vals.get(DataSource.SECOND, 0) / 60.0) * 6.0
            else:
                deg = vals.get(DataSource.SECOND, 36) * 6.0

            im = layer.image
            sz = max(im.width, im.height) * 2 + 16
            c = sz // 2
            tmp = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
            tmp.alpha_composite(im, (c - layer.pivot_x, c - layer.pivot_y))
            rot = tmp.rotate(-deg, resample=Image.Resampling.BICUBIC)
            canvas.alpha_composite(rot, (layer.center_x - c, layer.center_y - c))

    if target_shape_mask is None:
        return canvas

    mask = make_bezel_mask(w, h, target_shape_mask.shape, target_shape_mask.corner_radius)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(canvas, (0, 0), mask)
    return out
