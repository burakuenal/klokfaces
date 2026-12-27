"""
Native 4x-Supersampled Multi-Shape Adapter for `silk_ribbon` (Silk Ribbon).

Renders the violet -> cobalt -> emerald-mint -> cyan silk brushstroke ribbon
wallpaper ONCE cleanly edge-to-edge across the entire target canvas (zero inner rectangular
frame, zero feathered seam, zero shadow halo!) with transparent 4x-supersampled
ultra-light HUD rows and thin-outlined white vector icons aligned inside the safe zone of
any `round`, `rect`, or `pill` smartwatch display.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from klokfaces.core.catalog import REPO_ROOT, TargetDeviceProfile
from klokfaces.core.ir import (
    DataSource,
    DigitalNumberLayer,
    ImageListLayer,
    KlokFaceIR,
    Layer,
    StaticLayer,
    TextAlign,
)
from klokfaces.core.layout import (
    _cover_fill_artwork,
    compute_safe_transform,
    register_procedural_adapter,
    render_ir_mockup,
)
from klokfaces.core.locales import get_active_locale_override, resolve_locale
from klokfaces.core.text_shaping import detect_script, resolve_font, shape_text

SS = 4
RAW_BG = REPO_ROOT / "assets" / "silk_ribbon_bg_raw.jpg"
_SILK_ANIM_CACHE: dict[tuple[int, int, int], list[Image.Image]] = {}

C_WHITE = (255, 255, 255, 255)
C_AOD_INK = (152, 160, 170, 255)
C_AOD_DIM_INK = (118, 126, 138, 255)
C_SHADOW = (10, 22, 46, 126)
C_DIV = (255, 255, 255, 148)
C_AOD_DIV = (96, 108, 124, 104)

DOW_TR = ["Paz,", "Pzt,", "Sal,", "Çar,", "Per,", "Cum,", "Cmt,"]
MON_TR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
WEATHER_TR_7 = ["Açık", "Az Bulutlu", "Bulutlu", "Fırtına", "Yağmurlu", "Karlı", "Sisli"]

DOW_EN = ["Sun,", "Mon,", "Tue,", "Wed,", "Thu,", "Fri,", "Sat,"]
MON_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
WEATHER_EN_7 = ["Clear", "Fair", "Cloudy", "Storm", "Rainy", "Snowy", "Foggy"]
WEATHER_CODES_7 = [0, 1, 2, 4, 8, 15, 18]


def _silk_font(size_px: float, weight: int = 300) -> ImageFont.FreeTypeFont:
    return resolve_font("0123456789", size_px * SS, style="sans", weight=weight, width=100)


def _render_alpha_text(
    text: str,
    cell: tuple[int, int],
    font_px: float,
    weight: int = 320,
    color: tuple[int, int, int, int] = C_WHITE,
    shadow_px: float = 1.2,
    align: str = "center",
    ref_glyph: str = "0H",
    locale_code: str | None = None,
) -> Image.Image:
    w = max(2, int(cell[0]))
    h = max(2, int(cell[1]))
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)

    if locale_code is not None or detect_script(text) != "latin":
        display = shape_text(text)
        is_nl = detect_script(display) != "latin"
        eff_px = font_px
        eff_weight = max(480, weight) if is_nl else weight
        f = resolve_font(display, eff_px * SS, style="rounded", weight=eff_weight, locale_code=locale_code)
        bb = dr.textbbox((0, 0), display, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        if tw > 0 and th > 0 and (tw > (w - 3.0) * SS or th > (h - 1.5) * SS):
            fit = min(((w - 3.0) * SS) / tw, ((h - 1.5) * SS) / th)
            eff_px = max(5.0, eff_px * fit)
            f = resolve_font(display, eff_px * SS, style="rounded", weight=eff_weight, locale_code=locale_code)
            bb = dr.textbbox((0, 0), display, font=f)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
        if align == "left":
            tx = 1.5 * SS - bb[0]
        elif align == "right":
            tx = (w * SS - 1.5 * SS - tw) - bb[0]
        else:
            tx = (w * SS - tw) / 2.0 - bb[0]
        if is_nl:
            ty = (h * SS - th) / 2.0 - bb[1]
        else:
            hb = dr.textbbox((0, 0), ref_glyph, font=f)
            ty = (h * SS - (hb[3] - hb[1])) / 2.0 - hb[1]
        draw_txt = display
    else:
        f = _silk_font(font_px, weight=weight)
        bb = dr.textbbox((0, 0), text, font=f)
        hb = dr.textbbox((0, 0), ref_glyph, font=f)
        tw = bb[2] - bb[0]
        th = hb[3] - hb[1]
        if align == "left":
            tx = 1.5 * SS - bb[0]
        elif align == "right":
            tx = (w * SS - 1.5 * SS - tw) - bb[0]
        else:
            tx = (w * SS - tw) / 2.0 - bb[0]
        ty = (h * SS - th) / 2.0 - hb[1]
        draw_txt = text

    if shadow_px > 0:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((tx, ty + shadow_px * SS), draw_txt, font=f, fill=C_SHADOW)
        sh = sh.filter(ImageFilter.GaussianBlur(max(0.8, shadow_px * SS * 0.9)))
        im.alpha_composite(sh)

    ImageDraw.Draw(im).text((tx, ty), draw_txt, font=f, fill=color)
    return im.resize((w, h), Image.Resampling.LANCZOS)


def _with_icon_shadow(
    draw_fn,
    size: tuple[int, int],
    color: tuple[int, int, int, int],
    draw_shadow: bool,
    sh_off: float = 1.2,
) -> Image.Image:
    w = max(6, int(size[0]))
    h = max(6, int(size[1]))
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    if draw_shadow:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        draw_fn(ImageDraw.Draw(sh), C_SHADOW, 0.0, sh_off * SS)
        sh = sh.filter(ImageFilter.GaussianBlur(max(0.8, 1.1 * SS)))
        im.alpha_composite(sh)
    draw_fn(ImageDraw.Draw(im), color, 0.0, 0.0)
    return im.resize((w, h), Image.Resampling.LANCZOS)


def _make_weather_icon(
    code: int, size: tuple[int, int], color: tuple[int, int, int, int], draw_shadow: bool = True
) -> Image.Image:
    w, h = max(8, size[0]), max(8, size[1])
    k = (min(w, h) * SS) / 52.0
    lw = max(2, int(round(2.4 * k)))

    def draw_sun(dr, col, cx, cy, r_core, r0, r1, ox=0.0, oy=0.0):
        dr.ellipse([cx - r_core + ox, cy - r_core + oy, cx + r_core + ox, cy + r_core + oy], outline=col, width=lw)
        for i in range(8):
            a = math.radians(i * 45.0)
            dr.line(
                [(cx + r0 * math.cos(a) + ox, cy + r0 * math.sin(a) + oy),
                 (cx + r1 * math.cos(a) + ox, cy + r1 * math.sin(a) + oy)],
                fill=col,
                width=lw,
            )

    def draw_cloud(dr, col, cx, cy, sc, ox=0.0, oy=0.0):
        yb = cy + 8.0 * sc + oy
        dr.arc([cx - 16 * sc + ox, cy - 4 * sc + oy, cx - 2 * sc + ox, cy + 8 * sc + oy], 90, 260, fill=col, width=lw)
        dr.arc([cx - 10 * sc + ox, cy - 13 * sc + oy, cx + 8 * sc + ox, cy + 5 * sc + oy], 190, 355, fill=col, width=lw)
        dr.arc([cx + 2 * sc + ox, cy - 6 * sc + oy, cx + 16 * sc + ox, cy + 8 * sc + oy], 280, 90, fill=col, width=lw)
        dr.line([(cx - 9 * sc + ox, yb - 0.5 * k), (cx + 9 * sc + ox, yb - 0.5 * k)], fill=col, width=lw)

    def draw_fn(dr: ImageDraw.ImageDraw, col, ox: float, oy: float):
        cx, cy = w * SS / 2.0, h * SS / 2.0
        if code == 0:
            draw_sun(dr, col, cx, cy, 10.5 * k, 14.5 * k, 21.5 * k, ox, oy)
        elif code == 1:
            draw_sun(dr, col, cx - 6 * k, cy - 6 * k, 7.0 * k, 10.0 * k, 14.0 * k, ox, oy)
            draw_cloud(dr, col, cx + 3 * k, cy + 6 * k, 0.92 * k, ox, oy)
        elif code == 2:
            draw_cloud(dr, col, cx, cy + 2 * k, 1.18 * k, ox, oy)
        elif code == 4:
            draw_cloud(dr, col, cx, cy - 4 * k, 1.05 * k, ox, oy)
            pts = [
                (cx + 1 * k + ox, cy + 6 * k + oy),
                (cx - 5 * k + ox, cy + 14 * k + oy),
                (cx + 1 * k + ox, cy + 14 * k + oy),
                (cx - 3 * k + ox, cy + 22 * k + oy),
            ]
            dr.line(pts, fill=col, width=lw, joint="curve")
        elif code == 8:
            draw_cloud(dr, col, cx, cy - 5 * k, 1.05 * k, ox, oy)
            for rx in (-9, 0, 9):
                dr.line([(cx + rx * k + ox, cy + 8 * k + oy), (cx + (rx - 3.5) * k + ox, cy + 17 * k + oy)], fill=col, width=lw)
        elif code == 15:
            for i in range(6):
                a = math.radians(i * 60.0)
                dr.line([(cx + ox, cy + oy), (cx + 18 * k * math.cos(a) + ox, cy + 18 * k * math.sin(a) + oy)], fill=col, width=lw)
            dr.ellipse([cx - 4 * k + ox, cy - 4 * k + oy, cx + 4 * k + ox, cy + 4 * k + oy], fill=col)
        else:
            for dy, xw in ((-9, 17), (0, 20), (9, 14)):
                dr.line([(cx - xw * k + ox, cy + dy * k + oy), (cx + xw * k + ox, cy + dy * k + oy)], fill=col, width=lw)

    return _with_icon_shadow(draw_fn, (w, h), color, draw_shadow=draw_shadow, sh_off=1.2 * (min(w, h) / 52.0))


def _make_sneaker_circle_icon(
    size: tuple[int, int], color: tuple[int, int, int, int], draw_shadow: bool = True
) -> Image.Image:
    w, h = max(8, size[0]), max(8, size[1])
    k = (min(w, h) * SS) / 50.0
    lw = max(2, int(round(2.1 * k)))

    def draw_fn(dr: ImageDraw.ImageDraw, col, ox: float, oy: float):
        cx, cy = w * SS / 2.0, h * SS / 2.0
        r = 22.0 * k
        dr.ellipse([cx - r + ox, cy - r + oy, cx + r + ox, cy + r + oy], outline=col, width=lw)
        shoe = [
            (cx - 13 * k + ox, cy + 7 * k + oy),
            (cx - 13 * k + ox, cy + 2 * k + oy),
            (cx - 5 * k + ox, cy - 2 * k + oy),
            (cx + 2 * k + ox, cy - 10 * k + oy),
            (cx + 6 * k + ox, cy - 8 * k + oy),
            (cx + 12 * k + ox, cy - 11 * k + oy),
            (cx + 14 * k + ox, cy - 5 * k + oy),
            (cx + 5 * k + ox, cy + 4 * k + oy),
            (cx - 8 * k + ox, cy + 9 * k + oy),
            (cx - 13 * k + ox, cy + 7 * k + oy),
        ]
        dr.line(shoe, fill=col, width=max(1, int(round(2.0 * k))), joint="curve")
        dr.line([(cx - 11 * k + ox, cy + 6 * k + oy), (cx + 11 * k + ox, cy - 7 * k + oy)], fill=col, width=max(1, int(round(1.3 * k))))

    return _with_icon_shadow(draw_fn, (w, h), color, draw_shadow=draw_shadow, sh_off=1.2 * (min(w, h) / 50.0))


def _make_status_card_icon(
    size: tuple[int, int], color: tuple[int, int, int, int], draw_shadow: bool = True
) -> Image.Image:
    w, h = max(8, size[0]), max(8, size[1])
    k = (min(w, h) * SS) / 48.0
    lw = max(2, int(round(2.3 * k)))

    def draw_fn(dr: ImageDraw.ImageDraw, col, ox: float, oy: float):
        x0, y0, x1, y1 = 6 * k + ox, 8 * k + oy, 42 * k + ox, 42 * k + oy
        dr.rounded_rectangle([x0, y0, x1, y1], radius=5 * k, outline=col, width=lw)
        dr.line([(x0, y0 + 9 * k), (x1, y0 + 9 * k)], fill=col, width=lw)
        dr.line([(x0 + 10 * k, y0 - 4 * k), (x0 + 10 * k, y0 + 3 * k)], fill=col, width=lw)
        dr.line([(x1 - 10 * k, y0 - 4 * k), (x1 - 10 * k, y0 + 3 * k)], fill=col, width=lw)
        pulse = [
            (x0 + 5 * k, y0 + 22 * k),
            (x0 + 11 * k, y0 + 22 * k),
            (x0 + 14 * k, y0 + 15 * k),
            (x0 + 19 * k, y0 + 28 * k),
            (x0 + 23 * k, y0 + 19 * k),
            (x0 + 26 * k, y0 + 22 * k),
            (x1 - 5 * k, y0 + 22 * k),
        ]
        dr.line(pulse, fill=col, width=max(1, int(round(2.1 * k))), joint="curve")

    return _with_icon_shadow(draw_fn, (w, h), color, draw_shadow=draw_shadow, sh_off=1.2 * (min(w, h) / 48.0))


def _build_full_bleed_silk_bg(w: int, h: int, aod: bool) -> Image.Image:
    """Single seamless full-bleed Silk Ribbon canvas — zero inner box or shadow seam!"""
    if RAW_BG.is_file():
        raw = Image.open(RAW_BG).convert("RGBA")
        bg = _cover_fill_artwork(raw, w, h, v_bias=0.50)
    else:
        bg = Image.new("RGBA", (w, h), (33, 128, 198, 255))

    # One continuous full-canvas vertical readability scrim across 0..w x 0..h (no inner rectangle!)
    ys = np.arange(h, dtype=np.float32)
    y_split = h * 0.40
    alphas = np.where(
        ys < y_split,
        14.0,
        22.0 + 26.0 * np.clip((ys - y_split) / max(1.0, h - y_split), 0.0, 1.0),
    ).astype(np.uint8)
    scrim = np.zeros((h, w, 4), dtype=np.uint8)
    scrim[:, :, 0] = 8
    scrim[:, :, 1] = 22
    scrim[:, :, 2] = 46
    scrim[:, :, 3] = alphas[:, None]
    bg.alpha_composite(Image.fromarray(scrim, mode="RGBA"))

    if aod:
        # Smooth dark silk sheen across entire screen (< 12% OPR, zero rectangular border!)
        arr = np.asarray(bg).astype(np.float32)
        arr[:, :, :3] = np.clip(arr[:, :, :3] * 0.11, 0, 255)
        arr[:, :, 3] = 255
        bg = Image.fromarray(arr.astype(np.uint8), mode="RGBA")
    return bg


def _build_animated_silk_frames(w: int, h: int, hud_overlay: Image.Image, n_frames: int = 8) -> list[Image.Image]:
    """Generate seamless periodic flowing silk-ribbon wave frames with traveling specular sheen."""
    key = (w, h, n_frames)
    if key in _SILK_ANIM_CACHE:
        base_frames = _SILK_ANIM_CACHE[key]
    else:
        src = np.asarray(_build_full_bleed_silk_bg(w, h, aod=False).convert("RGB"), dtype=np.float32)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        yn = yy / max(1.0, float(h))
        xn = xx / max(1.0, float(w))
        amp_x = max(1.8, 4.5 * (w / 320.0))
        amp_y = max(1.5, 3.5 * (h / 360.0))
        diag = xn * 0.72 + yn * 0.69

        base_frames = []
        for i in range(n_frames):
            ph = (2.0 * math.pi * i) / float(n_frames)
            sx = np.clip(xx + amp_x * np.sin(2.0 * math.pi * yn * 1.5 + ph), 0.0, w - 1.001)
            sy = np.clip(yy + amp_y * np.cos(2.0 * math.pi * xn * 1.5 - ph), 0.0, h - 1.001)
            x0 = sx.astype(np.int32)
            y0 = sy.astype(np.int32)
            fx = (sx - x0)[:, :, None]
            fy = (sy - y0)[:, :, None]
            x1 = np.minimum(x0 + 1, w - 1)
            y1 = np.minimum(y0 + 1, h - 1)
            warped = (
                src[y0, x0] * (1.0 - fx) * (1.0 - fy)
                + src[y0, x1] * fx * (1.0 - fy)
                + src[y1, x0] * (1.0 - fx) * fy
                + src[y1, x1] * fx * fy
            )
            # Subtle traveling iridescent silk sheen gliding along the brushstrokes
            sheen = 0.5 + 0.5 * np.cos(2.0 * math.pi * (diag - i / float(n_frames)))
            gain = 1.0 + 0.14 * (sheen ** 2.6)[:, :, None]
            rgb = np.clip(warped * gain, 0.0, 255.0).astype(np.uint8)
            base_frames.append(Image.fromarray(rgb, mode="RGB").convert("RGBA"))

        if len(_SILK_ANIM_CACHE) >= 16:
            _SILK_ANIM_CACHE.pop(next(iter(_SILK_ANIM_CACHE)))
        _SILK_ANIM_CACHE[key] = base_frames

    out_frames: list[Image.Image] = []
    for bf in base_frames:
        fr = bf.copy()
        fr.alpha_composite(hud_overlay)
        out_frames.append(fr)
    return out_frames


def _compute_opr_pct(im: Image.Image) -> float:
    arr = np.asarray(im.convert("RGBA"))
    mask = arr[:, :, 3] > 20
    if not mask.any():
        return 0.0
    luma = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]) / 255.0
    return float(luma[mask].mean() * 100.0)


@register_procedural_adapter("silk_ribbon")
def build_silk_ribbon_native(dev: TargetDeviceProfile, lang: str = "en", aod: bool = False) -> KlokFaceIR:
    w, h = dev.width, dev.height
    override = get_active_locale_override()
    loc = resolve_locale(lang)
    is_tr = (loc.base_code == "tr") if override is not None else (lang == "tr")
    eff_loc = loc.code if override is not None else None
    if override is not None:
        dow_lbls = [
            f"{wd}," if detect_script(wd) in ("latin", "cyrillic", "greek") else wd
            for wd in loc.short_weekdays
        ]
        mon_lbls = list(loc.short_months)
        wx_lbls = list(loc.weather_labels)
        step_lbl, bat_lbl, cal_lbl, kcal_lbl = loc.hud_units
    else:
        dow_lbls = DOW_TR if is_tr else DOW_EN
        mon_lbls = MON_TR if is_tr else MON_EN
        wx_lbls = WEATHER_TR_7 if is_tr else WEATHER_EN_7
        step_lbl = "adım" if is_tr else "steps"
        bat_lbl = "Pil" if is_tr else "Battery"
        cal_lbl = "Kalori" if is_tr else "Energy"
        kcal_lbl = "kcal"

    scale, off_x, off_y = compute_safe_transform(320, 360, 54, dev)
    if dev.is_round:
        # Slightly fuller HUD utilization inside the circular bezel while keeping bottom row comfortably safe
        scale *= 1.03
        off_x = (w - 320.0 * scale) / 2.0
        off_y = (h - 360.0 * scale) / 2.0 - 2.0 * scale

    def px(val: float) -> int:
        return int(round(off_x + val * scale))

    def py(val: float) -> int:
        return int(round(off_y + val * scale))

    def sc(val: float, minimum: int = 1) -> int:
        return max(minimum, int(round(val * scale)))

    ink = C_AOD_INK if aod else C_WHITE
    dim_ink = C_AOD_DIM_INK if aod else C_WHITE
    div_col = C_AOD_DIV if aod else C_DIV
    sh_px = 0.0 if aod else max(0.6, 1.3 * scale)
    draw_sh = not aod

    # Build static HUD overlay (dividers, icons, labels) separately so Active mode can animate silk cleanly underneath
    hud_overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    # Translucent hairline horizontal dividers directly over the seamless silk canvas
    ddr = ImageDraw.Draw(hud_overlay)
    div_w = max(1, int(round(scale))) if w >= 280 else 1
    cx_w, cy_w = w / 2.0, h / 2.0
    r_w = min(w, h) / 2.0
    for dy_src in (228, 294):
        yy = py(dy_src)
        x0, x1 = px(12), px(308)
        if dev.is_round:
            dy_c = abs(yy - cy_w)
            if dy_c < r_w - 6:
                half_chord = math.sqrt(max(0.0, r_w * r_w - dy_c * dy_c)) - max(6.0, 10.0 * scale)
                x0 = max(x0, int(round(cx_w - half_chord)))
                x1 = min(x1, int(round(cx_w + half_chord)))
        if x1 > x0:
            ddr.line([(x0, yy), (x1, yy)], fill=div_col, width=div_w)

    # Static Row 2 sneaker icon + unit label
    sneaker = _make_sneaker_circle_icon((sc(50, 10), sc(50, 10)), dim_ink, draw_shadow=draw_sh)
    hud_overlay.alpha_composite(sneaker, (px(18), py(236)))
    hud_overlay.alpha_composite(
        _render_alpha_text(step_lbl, (sc(78, 20), sc(34, 10)), 24.0 * scale, weight=340, color=dim_ink, shadow_px=sh_px, align="left", locale_code=eff_loc),
        (px(188), py(248)),
    )

    # Static Row 3 vitals card icon + two-line labels
    card = _make_status_card_icon((sc(48, 10), sc(48, 10)), dim_ink, draw_shadow=draw_sh)
    hud_overlay.alpha_composite(card, (px(19), py(302)))
    lbl_sz = (21.0 if is_tr else 20.0) * scale
    hud_overlay.alpha_composite(
        _render_alpha_text(bat_lbl, (sc(66, 20), sc(26, 8)), lbl_sz, weight=360, color=dim_ink, shadow_px=sh_px, align="left", locale_code=eff_loc),
        (px(84), py(300)),
    )
    hud_overlay.alpha_composite(
        _render_alpha_text(cal_lbl, (sc(66, 20), sc(26, 8)), lbl_sz, weight=360, color=dim_ink, shadow_px=sh_px, align="left", locale_code=eff_loc),
        (px(84), py(327)),
    )
    hud_overlay.alpha_composite(
        _render_alpha_text(kcal_lbl, (sc(48, 16), sc(26, 8)), 19.0 * scale, weight=340, color=dim_ink, shadow_px=sh_px, align="left", locale_code=eff_loc),
        (px(224), py(328)),
    )

    # 1) Hero Ultra-Light Digital Time (HH:MM) metrics + colon
    t_cw, t_ch = sc(52, 12), sc(80, 18)
    colon_w = sc(22, 6)
    total_tw = t_cw * 4 + colon_w
    hx = (w - total_tw) // 2
    mx = hx + t_cw * 2 + colon_w
    time_y = py(16)

    col_im = Image.new("RGBA", (colon_w * SS, t_ch * SS), (0, 0, 0, 0))
    r_dot = max(2.0, 3.6 * scale * SS)
    if draw_sh:
        sh_c = Image.new("RGBA", col_im.size, (0, 0, 0, 0))
        sc_dr = ImageDraw.Draw(sh_c)
        for fy in (0.37, 0.72):
            cy_ = t_ch * SS * fy
            sc_dr.ellipse([colon_w * SS / 2 - r_dot, cy_ - r_dot + 1.2 * scale * SS, colon_w * SS / 2 + r_dot, cy_ + r_dot + 1.2 * scale * SS], fill=C_SHADOW)
        sh_c = sh_c.filter(ImageFilter.GaussianBlur(max(0.8, 1.2 * scale * SS)))
        col_im.alpha_composite(sh_c)
    cdr = ImageDraw.Draw(col_im)
    for fy in (0.37, 0.72):
        cy_ = t_ch * SS * fy
        cdr.ellipse([colon_w * SS / 2 - r_dot, cy_ - r_dot, colon_w * SS / 2 + r_dot, cy_ + r_dot], fill=ink)
    col_final = col_im.resize((colon_w, t_ch), Image.Resampling.LANCZOS)

    layers: list[Layer] = []
    if aod:
        bg = _build_full_bleed_silk_bg(w, h, aod=True)
        bg.alpha_composite(hud_overlay)
        layers.append(StaticLayer(name="dial", x=0, y=0, image=bg))
        layers.append(StaticLayer(name="colon", x=hx + t_cw * 2, y=time_y, image=col_final))
    else:
        hud_overlay.alpha_composite(col_final, (hx + t_cw * 2, time_y))
        silk_frames = _build_animated_silk_frames(w, h, hud_overlay, n_frames=8)
        layers.append(
            ImageListLayer(
                name="silk_wave",
                source=DataSource.SECOND,
                x=0,
                y=0,
                frames=silk_frames,
                values_ranges=[],
            )
        )

    time_digits = [
        _render_alpha_text(str(i), (t_cw, t_ch), 86.0 * scale, weight=230, color=ink, shadow_px=sh_px)
        for i in range(10)
    ]
    layers.append(
        DigitalNumberLayer(
            name="hour",
            source=DataSource.HOUR,
            x=hx,
            y=time_y,
            digits=time_digits,
            max_digits=2,
            align=TextAlign.LEFT,
            zero_pad=True,
        )
    )
    layers.append(
        DigitalNumberLayer(
            name="minute",
            source=DataSource.MINUTE,
            x=mx,
            y=time_y,
            digits=time_digits,
            max_digits=2,
            align=TextAlign.LEFT,
            zero_pad=True,
        )
    )

    # 2) Date Line ("Cum, 18 Ara" / "Fri, 18 Dec")
    date_y = py(104)
    date_h = sc(30, 8)
    dow_w = sc(74 if override is not None else 58, 16)
    day_dw = sc(16, 5)
    mon_w = sc(74 if override is not None else 56, 16)
    d_gap = sc(6, 2)
    dx0 = (w - (dow_w + d_gap + day_dw * 2 + d_gap + mon_w)) // 2

    layers.append(
        ImageListLayer(
            name="weekday",
            source=DataSource.WEEKDAY,
            x=dx0,
            y=date_y,
            frames=[_render_alpha_text(lbl, (dow_w, date_h), 25.0 * scale, weight=380, color=dim_ink, shadow_px=sh_px, align="right", locale_code=eff_loc) for lbl in dow_lbls],
            values_ranges=list(range(7)),
        )
    )
    day_digits = [
        _render_alpha_text(str(i), (day_dw, date_h), 25.0 * scale, weight=380, color=dim_ink, shadow_px=sh_px)
        for i in range(10)
    ]
    layers.append(
        DigitalNumberLayer(
            name="day",
            source=DataSource.DAY,
            x=dx0 + dow_w + d_gap,
            y=date_y,
            digits=day_digits,
            max_digits=2,
            align=TextAlign.LEFT,
            zero_pad=True,
        )
    )
    layers.append(
        ImageListLayer(
            name="month",
            source=DataSource.MONTH,
            x=dx0 + dow_w + d_gap + day_dw * 2 + d_gap,
            y=date_y,
            frames=[_render_alpha_text(lbl, (mon_w, date_h), 25.0 * scale, weight=380, color=dim_ink, shadow_px=sh_px, align="left", locale_code=eff_loc) for lbl in mon_lbls],
            values_ranges=list(range(1, 13)),
        )
    )

    # 3) Row 1: Weather Icon + Temperature (°C) + Weather Label
    wx_ic_sz = (sc(52, 12), sc(52, 12))
    layers.append(
        ImageListLayer(
            name="weather_icon",
            source=DataSource.WEATHER_TYPE,
            x=px(16),
            y=py(164),
            frames=[_make_weather_icon(code, wx_ic_sz, dim_ink, draw_shadow=draw_sh) for code in WEATHER_CODES_7],
            values_ranges=list(WEATHER_CODES_7),
        )
    )
    tmp_cw, tmp_ch = sc(20, 6), sc(38, 10)
    tmp_digits = [
        _render_alpha_text(str(i), (tmp_cw, tmp_ch), 34.0 * scale, weight=320, color=dim_ink, shadow_px=sh_px)
        for i in range(10)
    ]
    deg_suf = _render_alpha_text("°C", (sc(34, 10), tmp_ch), 28.0 * scale, weight=320, color=dim_ink, shadow_px=sh_px, align="left")
    layers.append(
        DigitalNumberLayer(
            name="weather_temp",
            source=DataSource.WEATHER_TEMP,
            x=px(82),
            y=py(172),
            digits=tmp_digits,
            max_digits=2,
            align=TextAlign.LEFT,
            zero_pad=False,
            suffix_image=deg_suf,
        )
    )
    wx_lbl_w, wx_lbl_h = sc(136, 30), sc(34, 10)
    layers.append(
        ImageListLayer(
            name="weather_label",
            source=DataSource.WEATHER_TYPE,
            x=px(176),
            y=py(174),
            frames=[_render_alpha_text(lbl, (wx_lbl_w, wx_lbl_h), 24.0 * scale, weight=320, color=dim_ink, shadow_px=sh_px, align="left", locale_code=eff_loc) for lbl in wx_lbls],
            values_ranges=list(WEATHER_CODES_7),
        )
    )

    # 4) Row 2: Live Steps
    stp_cw, stp_ch = sc(20, 6), sc(38, 10)
    stp_digits = [
        _render_alpha_text(str(i), (stp_cw, stp_ch), 35.0 * scale, weight=330, color=dim_ink, shadow_px=sh_px)
        for i in range(10)
    ]
    layers.append(
        DigitalNumberLayer(
            name="steps",
            source=DataSource.STEPS,
            x=px(178),
            y=py(243),
            digits=stp_digits,
            max_digits=5,
            align=TextAlign.RIGHT,
            zero_pad=False,
        )
    )

    # 5) Row 3: Live Battery % & Calories
    vit_cw, vit_ch = sc(14, 4), sc(26, 8)
    vit_digits = [
        _render_alpha_text(str(i), (vit_cw, vit_ch), 21.0 * scale, weight=380, color=dim_ink, shadow_px=sh_px)
        for i in range(10)
    ]
    pct_suf = _render_alpha_text("%", (sc(20, 6), vit_ch), 20.0 * scale, weight=380, color=dim_ink, shadow_px=sh_px, align="left")
    layers.append(
        DigitalNumberLayer(
            name="battery",
            source=DataSource.BATTERY,
            x=px(154),
            y=py(300),
            digits=vit_digits,
            max_digits=3,
            align=TextAlign.LEFT,
            zero_pad=False,
            suffix_image=pct_suf,
        )
    )
    layers.append(
        DigitalNumberLayer(
            name="calories",
            source=DataSource.CALORIES,
            x=px(154),
            y=py(327),
            digits=vit_digits,
            max_digits=4,
            align=TextAlign.LEFT,
            zero_pad=False,
        )
    )

    ir = KlokFaceIR(
        slug="silk_ribbon",
        face_id="88260918",
        title="Silk Ribbon AOD" if aod else "Silk Ribbon",
        lang=loc.code if override is not None else ("tr" if is_tr else "en"),
        category="Classic & Luxury",
        strap="black",
        canvas_width=w,
        canvas_height=h,
        corner_radius=dev.corner_radius,
        background_color=(0, 0, 0, 255) if aod else (33, 128, 198, 255),
        layers=layers,
    )
    ir.mockup_image = render_ir_mockup(ir, target_shape_mask=dev)

    if aod:
        opr = _compute_opr_pct(ir.mockup_image)
        if opr > 13.0:
            dim_k = max(0.30, min(0.88, 11.2 / opr))
            bg_arr = np.asarray(layers[0].image.convert("RGBA")).astype(np.float32)
            bg_arr[:, :, :3] = np.clip(bg_arr[:, :, :3] * dim_k, 0, 255)
            layers[0] = StaticLayer(name="dial", x=0, y=0, image=Image.fromarray(bg_arr.astype(np.uint8), mode="RGBA"))
            ir.mockup_image = render_ir_mockup(ir, target_shape_mask=dev)

    return ir
