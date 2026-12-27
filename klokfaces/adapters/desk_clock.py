"""
Native 4x-Supersampled Multi-Shape Procedural Adapters for the Industrial Desk Clocks:
  - `desk_analog`  (Industrial Clock 1 — Recessed Minimalist Analog, Light Warm Putty-Stone)
  - `desk_lcd`     (Industrial Digital 1 — Recessed 3-Row 7-Segment LCD, Light Warm Putty-Stone)

Warm industrial matte putty-stone palette:
  - Warm Putty-Stone ABS Shell:  #DFDED8 -> #CFCECA (with subtle matte micro-grain, clean edge-to-edge)
  - Recessed Analog Dish:        #D8D6CF (with realistic 3D top-left bevel shadow & lower-right catch light)
  - Spotless Matte LCD Glass:    #C5C8C1 (zero ghost-segment clutter)
  - Warm Industrial Charcoal:    #363633 (dots, hands, 7-segment digits)
  - Signal Orange:               #F5682B (tactile edge snooze/switch accent on Rect shells)

Both faces build 100% live hardware layers (`AnalogHandLayer` / `DigitalNumberLayer`)
for all 12 smartwatch ecosystems (`rect`, `round`, `pill`) plus pure-black `< 6%` OPR OLED AOD.
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from klokfaces.core.catalog import TargetDeviceProfile
from klokfaces.core.ir import (
    AnalogHandLayer,
    DataSource,
    DigitalNumberLayer,
    KlokFaceIR,
    Layer,
    StaticLayer,
    TextAlign,
)
from klokfaces.core.layout import register_procedural_adapter, render_ir_mockup
from klokfaces.core.text_shaping import resolve_font

SS = 4

# Industrial Desk Clock Palette (Light Putty-Stone ONLY)
C_SHELL_TOP = (223, 222, 216, 255)
C_SHELL_BOT = (207, 206, 201, 255)
C_DISH = (216, 214, 207, 255)
C_LCD = (197, 200, 193, 255)
C_INK = (54, 54, 51, 255)
C_INK_SOFT = (74, 74, 70, 255)
C_SHADOW = (118, 118, 112, 148)
C_HIGHLIGHT = (244, 243, 238, 195)
C_ORANGE = (245, 104, 43, 255)
C_SEC_STONE = (168, 166, 159, 255)
C_SEC_RIM = (128, 127, 121, 210)
C_BLACK = (0, 0, 0, 255)


def _font(px: float, bold: bool = False) -> ImageFont.FreeTypeFont:
    return resolve_font("date 0123", max(8.0, float(px)), style="sans", weight=700 if bold else 400)


def _make_stone_base(cw: int, ch: int, seed: int = 11) -> Image.Image:
    arr = np.empty((ch, cw, 4), dtype=np.float32)
    t = np.linspace(0.0, 1.0, ch, dtype=np.float32)[:, None, None]
    top = np.array(C_SHELL_TOP[:3], dtype=np.float32)[None, None, :]
    bot = np.array(C_SHELL_BOT[:3], dtype=np.float32)[None, None, :]
    arr[:, :, :3] = top * (1.0 - t) + bot * t
    rng = np.random.default_rng(seed)
    arr[:, :, :3] += rng.normal(0.0, 1.35, size=(ch, cw, 1)).astype(np.float32)
    arr[:, :, :3] = np.clip(arr[:, :, :3], 0.0, 255.0)
    arr[:, :, 3] = 255.0
    return Image.fromarray(arr.astype(np.uint8), mode="RGBA")


def _add_grain_rgba(im: Image.Image, sigma: float = 1.0, seed: int = 12) -> Image.Image:
    arr = np.asarray(im.convert("RGBA")).astype(np.float32)
    rng = np.random.default_rng(seed)
    arr[:, :, :3] = np.clip(arr[:, :, :3] + rng.normal(0.0, sigma, size=(arr.shape[0], arr.shape[1], 1)), 0.0, 255.0)
    return Image.fromarray(arr.astype(np.uint8), mode="RGBA")


def _draw_recessed_cavity(
    canvas: Image.Image,
    shape: str,
    box: tuple[float, float, float, float],
    radius: float,
    fill_col: tuple[int, int, int, int],
    blur_px: float,
    offset_px: float,
) -> None:
    cw, ch = canvas.size
    x0, y0, x1, y1 = box
    dr0 = ImageDraw.Draw(canvas)
    if shape == "round":
        dr0.ellipse([x0, y0, x1, y1], fill=fill_col)
    else:
        dr0.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=fill_col)

    mask = Image.new("L", (cw, ch), 0)
    mdr = ImageDraw.Draw(mask)
    if shape == "round":
        mdr.ellipse([x0, y0, x1, y1], fill=255)
    else:
        mdr.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=255)

    sh = Image.new("RGBA", (cw, ch), C_SHADOW)
    sa = Image.new("L", (cw, ch), 255)
    sdr = ImageDraw.Draw(sa)
    if shape == "round":
        sdr.ellipse([x0 + offset_px, y0 + offset_px, x1 + offset_px, y1 + offset_px], fill=0)
    else:
        sdr.rounded_rectangle([x0 + offset_px, y0 + offset_px, x1 + offset_px, y1 + offset_px], radius=radius, fill=0)
    sa = ImageChops.multiply(sa.filter(ImageFilter.GaussianBlur(blur_px)), mask)
    sa = Image.fromarray((np.asarray(sa).astype(np.float32) * (C_SHADOW[3] / 255.0)).astype(np.uint8), mode="L")
    sh.putalpha(sa)
    canvas.alpha_composite(sh)

    hi = Image.new("RGBA", (cw, ch), C_HIGHLIGHT)
    ha = Image.new("L", (cw, ch), 255)
    hdr = ImageDraw.Draw(ha)
    ox = -offset_px * 0.55
    if shape == "round":
        hdr.ellipse([x0 + ox, y0 + ox, x1 + ox, y1 + ox], fill=0)
    else:
        hdr.rounded_rectangle([x0 + ox, y0 + ox, x1 + ox, y1 + ox], radius=radius, fill=0)
    ha = ImageChops.multiply(ha.filter(ImageFilter.GaussianBlur(blur_px * 0.5)), mask)
    ha = Image.fromarray((np.asarray(ha).astype(np.float32) * (C_HIGHLIGHT[3] / 255.0)).astype(np.uint8), mode="L")
    hi.putalpha(ha)
    canvas.alpha_composite(hi)

    seam = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    smd = ImageDraw.Draw(seam)
    scol = (122, 122, 116, 120)
    lw = max(2, int(round(1.0 * SS)))
    if shape == "round":
        smd.ellipse([x0, y0, x1, y1], outline=scol, width=lw)
    else:
        smd.rounded_rectangle([x0, y0, x1, y1], radius=radius, outline=scol, width=lw)
    canvas.alpha_composite(seam)


# ---------------------------------------------------------------------------
# Sculpted Industrial Analog Hand Builders (Pointing 12 o'clock for Hardware Rotation)
# ---------------------------------------------------------------------------
def _build_capsule_hand(
    length_px: float,
    tail_px: float,
    width_px: float,
    cap_r_px: float,
    aod: bool,
    second: bool = False,
) -> tuple[Image.Image, int, int]:
    pad = 8
    hw_box = max(int(math.ceil(max(width_px, cap_r_px * 2.0) / 2.0)) + pad, 10)
    w = hw_box * 2
    piv_y = int(math.ceil(length_px)) + pad
    h = piv_y + int(math.ceil(max(tail_px, cap_r_px))) + pad
    if w % 2 == 1:
        w += 1
    if h % 2 == 1:
        h += 1
    piv_x = w // 2

    cw, ch = w * SS, h * SS
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    px, py = piv_x * SS, piv_y * SS
    L = length_px * SS
    T = tail_px * SS
    W = width_px * SS
    hw = W / 2.0

    if not aod:
        # Subtle baked soft drop shadow underneath each hand for tactile recessed depth
        sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        sdr = ImageDraw.Draw(sh)
        off = max(1.5, width_px * 0.22) * SS
        scol = (32, 32, 28, 42 if second else 62)
        sdr.line([(px + off, py + T + off), (px + off, py - L + off)], fill=scol, width=max(2, int(round(W * 1.05))))
        sdr.ellipse([px - hw + off, py - L - hw + off, px + hw + off, py - L + hw + off], fill=scol)
        if not second and cap_r_px > 0:
            cr = cap_r_px * SS
            sdr.ellipse([px - cr + off, py - cr + off, px + cr + off, py + cr + off], fill=scol)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(max(1.8, width_px * 0.24) * SS)))

    dr = ImageDraw.Draw(im)
    if second:
        edge = C_SEC_RIM
        col = C_SEC_STONE
        dr.line([(px, py + T), (px, py - L)], fill=edge, width=max(2, int(round(W + 0.9 * SS))))
        dr.line([(px, py + T), (px, py - L)], fill=col, width=max(2, int(round(W))))
        dr.ellipse([px - hw, py - L - hw, px + hw, py - L + hw], fill=col)
    else:
        col = (162, 162, 156, 255) if aod else C_INK
        hi = (182, 182, 176, 255) if aod else (72, 72, 68, 85)
        dr.line([(px, py + T), (px, py - L)], fill=col, width=max(2, int(round(W))))
        dr.ellipse([px - hw, py - L - hw, px + hw, py - L + hw], fill=col)
        dr.ellipse([px - hw, py + T - hw, px + hw, py + T + hw], fill=col)
        dr.line([(px, py - L * 0.14), (px, py - L * 0.90)], fill=hi, width=max(1, int(round(W * 0.16))))
        if cap_r_px > 0:
            cr = cap_r_px * SS
            dr.ellipse([px - cr, py - cr, px + cr, py + cr], fill=col)
            if not aod:
                dr.ellipse([px - cr * 0.68, py - cr * 0.68, px + cr * 0.68, py + cr * 0.68], fill=(66, 66, 62, 80))
                dr.ellipse([px - cr * 0.54, py - cr * 0.54, px + cr * 0.54, py + cr * 0.54], fill=col)

    return im.resize((w, h), Image.Resampling.LANCZOS), piv_x, piv_y


# ---------------------------------------------------------------------------
# Custom Chamfered 7-Segment Digit Sprite Generator (0..9) — Zero Ghost Clutter
# ---------------------------------------------------------------------------
_SEG_MAP = {
    "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc",
    "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abfgcd",
}


def _render_7seg_digit_sprites(
    gw_px: int, gh_px: int, col: tuple[int, int, int, int], pad_x_px: int = 0
) -> list[Image.Image]:
    """Render 0..9 chamfered 7-segment sprites with baked horizontal advance padding (so spacing=0 works identically on all 12 ecosystems)."""
    gw = max(6, gw_px)
    gh = max(10, gh_px)
    pad_l = max(0, pad_x_px // 2)
    pad_r = max(0, pad_x_px - pad_l)
    adv_w = gw + pad_l + pad_r

    dw, dh = float(gw * SS), float(gh * SS)
    ox = float(pad_l * SS)
    th = max(2.2 * SS, dw * 0.205)
    gap = th * 0.23
    ht = th / 2.0
    ym = dh / 2.0

    def h_seg(ax0: float, ax1: float, ay: float):
        return [(ox + ax0 + gap, ay), (ox + ax0 + gap + ht, ay - ht), (ox + ax1 - gap - ht, ay - ht),
                (ox + ax1 - gap, ay), (ox + ax1 - gap - ht, ay + ht), (ox + ax0 + gap + ht, ay + ht)]

    def v_seg(ax: float, ay0: float, ay1: float):
        return [(ox + ax, ay0 + gap), (ox + ax + ht, ay0 + gap + ht), (ox + ax + ht, ay1 - gap - ht),
                (ox + ax, ay1 - gap), (ox + ax - ht, ay1 - gap - ht), (ox + ax - ht, ay0 + gap + ht)]

    segs = {
        "a": h_seg(ht, dw - ht, ht),
        "g": h_seg(ht, dw - ht, ym),
        "d": h_seg(ht, dw - ht, dh - ht),
        "f": v_seg(ht, ht, ym),
        "b": v_seg(dw - ht, ht, ym),
        "e": v_seg(ht, ym, dh - ht),
        "c": v_seg(dw - ht, ym, dh - ht),
    }

    sprites: list[Image.Image] = []
    for d in range(10):
        im = Image.new("RGBA", (adv_w * SS, gh * SS), (0, 0, 0, 0))
        dr = ImageDraw.Draw(im)
        for k in _SEG_MAP[str(d)]:
            dr.polygon(segs[k], fill=col)
        sprites.append(im.resize((adv_w, gh), Image.Resampling.LANCZOS))
    return sprites


def _draw_mini_alarm_icon(dr: ImageDraw.ImageDraw, cx: float, cy: float, r: float, col=C_INK) -> None:
    lw = max(2, int(round(r * 0.145)))
    dr.ellipse([cx - r * 0.78, cy - r * 0.72, cx + r * 0.78, cy + r * 0.84], outline=col, width=lw)
    dr.arc([cx - r * 1.06, cy - r * 1.08, cx - r * 0.28, cy - r * 0.30], start=130, end=310, fill=col, width=lw)
    dr.arc([cx + r * 0.28, cy - r * 1.08, cx + r * 1.06, cy - r * 0.30], start=230, end=50, fill=col, width=lw)
    dr.line([(cx - r * 0.45, cy + r * 0.75), (cx - r * 0.68, cy + r * 1.04)], fill=col, width=lw)
    dr.line([(cx + r * 0.45, cy + r * 0.75), (cx + r * 0.68, cy + r * 1.04)], fill=col, width=lw)
    dr.line([(cx, cy + r * 0.08), (cx, cy - r * 0.40)], fill=col, width=lw)
    dr.line([(cx, cy + r * 0.08), (cx + r * 0.34, cy + r * 0.20)], fill=col, width=lw)


def _draw_mini_clock_icon(dr: ImageDraw.ImageDraw, cx: float, cy: float, r: float, col=C_INK_SOFT) -> None:
    lw = max(2, int(round(r * 0.145)))
    dr.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=lw)
    dr.line([(cx, cy), (cx, cy - r * 0.56)], fill=col, width=lw)
    dr.line([(cx, cy), (cx + r * 0.42, cy + r * 0.22)], fill=col, width=lw)


def _draw_mini_play_icon(dr: ImageDraw.ImageDraw, cx: float, cy: float, r: float, col=C_INK_SOFT) -> None:
    lw = max(2, int(round(r * 0.145)))
    dr.polygon([(cx - r * 0.58, cy - r * 0.76), (cx + r * 0.78, cy), (cx - r * 0.58, cy + r * 0.76)], outline=col, width=lw)


# ===========================================================================
# 1. INDUSTRIAL CLOCK 1 (`desk_analog`) — Recessed Minimalist Analog
# ===========================================================================
@register_procedural_adapter("desk_analog")
def build_desk_analog_native(dev: TargetDeviceProfile, lang: str = "en", aod: bool = False) -> KlokFaceIR:
    w, h = dev.width, dev.height
    cw, ch = w * SS, h * SS
    cx, cy = cw / 2.0, ch / 2.0
    is_tall_pill = dev.is_pill or (h / max(1.0, float(w)) > 1.45)
    sc = min(w, h) / 432.0

    hand_cx = w // 2
    hand_cy = h // 2

    if aod:
        im = Image.new("RGBA", (cw, ch), C_BLACK)
        dr = ImageDraw.Draw(im)
        if is_tall_pill:
            pad_x, pad_y = cw * 0.11, ch * 0.06
            dr.rounded_rectangle([pad_x, pad_y, cw - pad_x, ch - pad_y], radius=(cw - 2 * pad_x) / 2.0, outline=(42, 42, 40, 255), width=max(2, SS))
            coords = [
                (0.50, 0.12), (0.71, 0.21), (0.79, 0.35), (0.81, 0.50), (0.79, 0.65), (0.71, 0.79),
                (0.50, 0.88), (0.29, 0.79), (0.21, 0.65), (0.19, 0.50), (0.21, 0.35), (0.29, 0.21),
            ]
            dr_r = max(2.8, w * 0.022) * SS
            for fx, fy in coords:
                dr.ellipse([cw * fx - dr_r, ch * fy - dr_r, cw * fx + dr_r, ch * fy + dr_r], fill=(124, 124, 118, 255))
            hr_len, mn_len = min(w * 0.25, h * 0.14), min(w * 0.36, h * 0.22)
            hr_w, mn_w, cap_r = max(3.6, w * 0.036), max(2.8, w * 0.028), max(4.2, w * 0.044)
        else:
            r_ring = min(cw, ch) * 0.44
            dr.ellipse([cx - r_ring, cy - r_ring, cx + r_ring, cy + r_ring], outline=(40, 40, 38, 255), width=max(2, SS))
            dr_r = max(2.6, min(w, h) * 0.015) * SS
            for i in range(12):
                a = math.radians(i * 30.0 - 90.0)
                px, py = cx + r_ring * 0.83 * math.cos(a), cy + r_ring * 0.83 * math.sin(a)
                dr.ellipse([px - dr_r, py - dr_r, px + dr_r, py + dr_r], fill=(134, 134, 128, 255))
            r_px = r_ring / SS
            hr_len, mn_len = r_px * 0.54, r_px * 0.76
            hr_w, mn_w, cap_r = max(4.0, min(w, h) * 0.025), max(3.0, min(w, h) * 0.019), max(4.6, min(w, h) * 0.032)
        sc_len = 0.0
        sec_w = 0.0
    else:
        im = _make_stone_base(cw, ch, seed=11)
        if is_tall_pill:
            pad_x, pad_y = cw * 0.10, ch * 0.055
            dish_r = (cw - 2 * pad_x) / 2.0
            _draw_recessed_cavity(im, "pill", (pad_x, pad_y, cw - pad_x, ch - pad_y), dish_r, C_DISH, 10.0 * sc * SS, 5.2 * sc * SS)
            dr = ImageDraw.Draw(im)
            coords = [
                (0.50, 0.12), (0.71, 0.21), (0.79, 0.35), (0.81, 0.50), (0.79, 0.65), (0.71, 0.79),
                (0.50, 0.88), (0.29, 0.79), (0.21, 0.65), (0.19, 0.50), (0.21, 0.35), (0.29, 0.21),
            ]
            dot_r = max(3.2, w * 0.025) * SS
            for fx, fy in coords:
                dr.ellipse([cw * fx - dot_r, ch * fy - dot_r, cw * fx + dot_r, ch * fy + dot_r], fill=C_INK)
            hr_len, mn_len, sc_len = min(w * 0.26, h * 0.145), min(w * 0.36, h * 0.225), min(w * 0.39, h * 0.245)
            hr_w, mn_w, sec_w = max(4.4, w * 0.044), max(3.6, w * 0.035), max(1.8, w * 0.015)
            cap_r = max(5.2, w * 0.052)
        else:
            dish_r = min(cw, ch) * (0.452 if dev.is_round else 0.422)
            dish_cy = cy if dev.is_round else cy - ch * 0.015
            hand_cy = int(round(dish_cy / SS))
            _draw_recessed_cavity(im, "round", (cx - dish_r, dish_cy - dish_r, cx + dish_r, dish_cy + dish_r), dish_r, C_DISH, 14.5 * sc * SS, 7.2 * sc * SS)
            dr = ImageDraw.Draw(im)
            r_dot = dish_r * 0.835
            dot_r = max(3.2, min(w, h) * 0.0145) * SS
            for i in range(12):
                ang = math.radians(i * 30.0 - 90.0)
                px, py = cx + r_dot * math.cos(ang), dish_cy + r_dot * math.sin(ang)
                dr.ellipse([px - dot_r, py - dot_r, px + dot_r, py + dot_r], fill=C_INK)
            if not dev.is_round:
                dr.rounded_rectangle([cw * 0.65, ch * 0.012, cw * 0.79, ch * 0.036], radius=max(2.0, 3.5 * sc * SS), fill=C_ORANGE)

            r_px = dish_r / SS
            hr_len, mn_len, sc_len = r_px * 0.54, r_px * 0.78, r_px * 0.81
            hr_w = max(5.2, min(w, h) * 0.029)
            mn_w = max(4.2, min(w, h) * 0.0225)
            sec_w = max(2.0, min(w, h) * 0.0095)
            cap_r = max(6.0, min(w, h) * 0.042)
        im = _add_grain_rgba(im, sigma=1.0, seed=12)

    layers: list[Layer] = [StaticLayer(name="dial", x=0, y=0, image=im.resize((w, h), Image.Resampling.LANCZOS))]

    if not aod:
        sc_im, spx, spy = _build_capsule_hand(sc_len, sec_w * 2.0, sec_w, 0.0, aod=False, second=True)
        layers.append(AnalogHandLayer(name="second_hand", source=DataSource.SECOND, center_x=hand_cx, center_y=hand_cy, pivot_x=spx, pivot_y=spy, image=sc_im, max_value=60, max_degrees=3600))

    hr_im, hpx, hpy = _build_capsule_hand(hr_len, hr_w * 0.42, hr_w, 0.0, aod=aod, second=False)
    mn_im, mpx, mpy = _build_capsule_hand(mn_len, mn_w * 0.42, mn_w, cap_r, aod=aod, second=False)
    layers.append(AnalogHandLayer(name="hour_hand", source=DataSource.HOUR, center_x=hand_cx, center_y=hand_cy, pivot_x=hpx, pivot_y=hpy, image=hr_im, max_value=720, max_degrees=3600))
    layers.append(AnalogHandLayer(name="minute_hand", source=DataSource.MINUTE, center_x=hand_cx, center_y=hand_cy, pivot_x=mpx, pivot_y=mpy, image=mn_im, max_value=60, max_degrees=3600))

    ir = KlokFaceIR(
        slug="desk_analog",
        face_id="88260974",
        title="Industrial Clock 1 AOD" if aod else "Industrial Clock 1",
        lang="en",
        category="Classic & Luxury",
        strap="cream",
        canvas_width=w,
        canvas_height=h,
        corner_radius=dev.corner_radius,
        background_color=C_BLACK if aod else C_SHELL_TOP,
        layers=layers,
    )
    ir.mockup_image = render_ir_mockup(ir, target_shape_mask=dev)
    return ir


# ===========================================================================
# 2. INDUSTRIAL DIGITAL 1 (`desk_lcd`) — Recessed 3-Row 7-Segment LCD
# ===========================================================================
@register_procedural_adapter("desk_lcd")
def build_desk_lcd_native(dev: TargetDeviceProfile, lang: str = "en", aod: bool = False) -> KlokFaceIR:
    w, h = dev.width, dev.height
    cw, ch = w * SS, h * SS
    cx = cw / 2.0
    is_tall_pill = dev.is_pill or (h / max(1.0, float(w)) > 1.45)
    sc = min(w, h) / 432.0
    layers: list[Layer] = []

    if aod:
        im = Image.new("RGBA", (cw, ch), C_BLACK)
        dr = ImageDraw.Draw(im)
        fg = (144, 148, 142, 255)
        if is_tall_pill:
            gw = max(14, int(round(w * 0.30)))
            gh = max(24, int(round(h * 0.175)))
            sp = max(4, int(round(w * 0.06)))
            adv = gw + sp
            sx = (w - 2 * adv) // 2
            digs = _render_7seg_digit_sprites(gw, gh, fg, pad_x_px=sp)
            layers.append(StaticLayer(name="dial", x=0, y=0, image=im.resize((w, h), Image.Resampling.LANCZOS)))
            layers.append(DigitalNumberLayer(name="hour", source=DataSource.HOUR, x=sx, y=int(round(h * 0.27)), digits=digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
            layers.append(DigitalNumberLayer(name="minute", source=DataSource.MINUTE, x=sx, y=int(round(h * 0.51)), digits=digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        else:
            gw = max(12, int(round(w * 0.145)))
            gh = max(20, int(round(h * 0.22)))
            sp = max(2, int(round(w * 0.028)))
            sp_l, sp_r = sp // 2, sp - sp // 2
            adv = gw + sp
            col_w = max(8, int(round(w * 0.068)))
            col_extra = max(2, col_w - sp)
            tot_w = 4 * adv + col_extra
            sx = (w - tot_w) // 2
            sx_r = sx + 2 * adv + col_extra
            sy = (h - gh) // 2
            dot_x = ((sx + 2 * adv - sp_r) + (sx_r + sp_l)) / 2.0 * SS
            dot_r = max(3.0, gw * 0.135) * SS
            dr.ellipse([dot_x - dot_r, (sy + gh * 0.32) * SS - dot_r, dot_x + dot_r, (sy + gh * 0.32) * SS + dot_r], fill=fg)
            dr.ellipse([dot_x - dot_r, (sy + gh * 0.68) * SS - dot_r, dot_x + dot_r, (sy + gh * 0.68) * SS + dot_r], fill=fg)
            digs = _render_7seg_digit_sprites(gw, gh, fg, pad_x_px=sp)
            layers.append(StaticLayer(name="dial", x=0, y=0, image=im.resize((w, h), Image.Resampling.LANCZOS)))
            layers.append(DigitalNumberLayer(name="hour", source=DataSource.HOUR, x=sx, y=sy, digits=digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
            layers.append(DigitalNumberLayer(name="minute", source=DataSource.MINUTE, x=sx_r, y=sy, digits=digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))

        ir = KlokFaceIR(
            slug="desk_lcd",
            face_id="88260975",
            title="Industrial Digital 1 AOD",
            lang="en",
            category="Digital & Calendar",
            strap="cream",
            canvas_width=w,
            canvas_height=h,
            corner_radius=dev.corner_radius,
            background_color=C_BLACK,
            layers=layers,
        )
        ir.mockup_image = render_ir_mockup(ir, target_shape_mask=dev)
        return ir

    im = _make_stone_base(cw, ch, seed=21)

    if is_tall_pill:
        pad_x, pad_y = cw * 0.10, ch * 0.055
        lr = (cw - 2 * pad_x) * 0.44
        bx0, by0, bx1, by1 = pad_x, pad_y, cw - pad_x, ch - pad_y
        _draw_recessed_cavity(im, "rect", (bx0, by0, bx1, by1), lr, C_LCD, 10.0 * sc * SS, 5.0 * sc * SS)
        iw_px, ih_px = (bx1 - bx0) / SS, (by1 - by0) / SS
        bx0_px, by0_px = bx0 / SS, by0 / SS

        gw = max(14, int(round(iw_px * 0.35)))
        gh = max(22, int(round(ih_px * 0.185)))
        sp = max(4, int(round(iw_px * 0.08)))
        adv = gw + sp
        sx = int(round(bx0_px + (iw_px - 2 * adv) / 2.0))
        y_hr = int(round(by0_px + ih_px * 0.10))
        y_mn = int(round(by0_px + ih_px * 0.31))

        sgw = max(8, int(round(iw_px * 0.175)))
        sgh = max(14, int(round(ih_px * 0.095)))
        ssp = max(2, int(round(iw_px * 0.03)))
        ssp_l, ssp_r = ssp // 2, ssp - ssp // 2
        sadv = sgw + ssp
        scol = max(5, int(round(iw_px * 0.065)))
        scol_extra = max(2, scol - ssp)
        stx = int(round(bx0_px + (iw_px - (4 * sadv + scol_extra)) / 2.0))
        stx_r = stx + 2 * sadv + scol_extra
        sty = int(round(by0_px + ih_px * 0.58))

        dr = ImageDraw.Draw(im)
        dot_x = ((stx + 2 * sadv - ssp_r) + (stx_r + ssp_l)) / 2.0 * SS
        dot_r = max(2.2, sgw * 0.12) * SS
        dr.ellipse([dot_x - dot_r, (sty + sgh) * SS - dot_r * 2.0, dot_x + dot_r, (sty + sgh) * SS], fill=C_INK)

        im = _add_grain_rgba(im, sigma=1.0, seed=22)
        layers.append(StaticLayer(name="dial", x=0, y=0, image=im.resize((w, h), Image.Resampling.LANCZOS)))
        big_digs = _render_7seg_digit_sprites(gw, gh, C_INK, pad_x_px=sp)
        sm_digs = _render_7seg_digit_sprites(sgw, sgh, C_INK, pad_x_px=ssp)
        layers.append(DigitalNumberLayer(name="hour", source=DataSource.HOUR, x=sx, y=y_hr, digits=big_digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        layers.append(DigitalNumberLayer(name="minute", source=DataSource.MINUTE, x=sx, y=y_mn, digits=big_digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        layers.append(DigitalNumberLayer(name="day", source=DataSource.DAY, x=stx, y=sty, digits=sm_digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        layers.append(DigitalNumberLayer(name="month", source=DataSource.MONTH, x=stx_r, y=sty, digits=sm_digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
    else:
        if dev.is_round:
            bx0, by0, bx1, by1 = cw * 0.155, ch * 0.180, cw * 0.845, ch * 0.775
            lr = min(cw, ch) * 0.048
            _draw_recessed_cavity(im, "rect", (bx0, by0, bx1, by1), lr, C_LCD, 11.0 * sc * SS, 5.5 * sc * SS)
        else:
            bx0, by0, bx1, by1 = cw * 0.085, ch * 0.086, cw * 0.915, ch * 0.822
            lr = min(cw, ch) * 0.042
            _draw_recessed_cavity(im, "rect", (bx0, by0, bx1, by1), lr, C_LCD, 12.5 * sc * SS, 6.0 * sc * SS)
            dr = ImageDraw.Draw(im)
            dr.rounded_rectangle([cw * 0.012, ch * 0.62, cw * 0.038, ch * 0.74], radius=max(2.0, 3.5 * sc * SS), fill=C_ORANGE)
            iy_b = ch * 0.898
            ir_b = min(w, h) * 0.028 * SS
            _draw_mini_clock_icon(dr, cw * 0.50, iy_b, ir_b, C_INK_SOFT)
            _draw_mini_alarm_icon(dr, cw * 0.68, iy_b, ir_b * 0.96, C_INK_SOFT)
            _draw_mini_play_icon(dr, cw * 0.85, iy_b, ir_b * 0.86, C_INK_SOFT)

        iw_px, ih_px = (bx1 - bx0) / SS, (by1 - by0) / SS
        bx0_px, by0_px, bx1_px = bx0 / SS, by0 / SS, bx1 / SS
        pad_x, pad_y = iw_px * 0.058, ih_px * 0.058
        rh = max(14, int(round((ih_px - 2 * pad_y) * 0.295)))
        rgap = (ih_px - 2 * pad_y - 3 * rh) / 2.0
        gw = max(9, int(round(iw_px * 0.148)))
        sp = max(2, int(round(iw_px * 0.030)))
        sp_l, sp_r = sp // 2, sp - sp // 2
        adv = gw + sp
        col_w = max(6, int(round(iw_px * 0.068)))
        col_extra = max(2, col_w - sp)
        gx0 = int(round(bx1_px - pad_x - (4 * adv + col_extra - sp_r)))
        gx_r = gx0 + 2 * adv + col_extra

        y_r0 = int(round(by0_px + pad_y))
        y_r1 = int(round(by0_px + pad_y + rh + rgap))
        y_r2 = int(round(by0_px + pad_y + 2 * (rh + rgap)))

        # Crisp static LCD colon (Row 1), `date` label (Row 2), and alarm-clock icon (Row 3)
        dr = ImageDraw.Draw(im)
        dot_x = ((gx0 + 2 * adv - sp_r) + (gx_r + sp_l)) / 2.0 * SS
        r_dot = max(2.2, gw * 0.135) * SS
        dr.ellipse([dot_x - r_dot, (y_r0 + rh * 0.30) * SS - r_dot, dot_x + r_dot, (y_r0 + rh * 0.30) * SS + r_dot], fill=C_INK)
        dr.ellipse([dot_x - r_dot, (y_r0 + rh * 0.70) * SS - r_dot, dot_x + r_dot, (y_r0 + rh * 0.70) * SS + r_dot], fill=C_INK)
        f_lbl = _font((bx1 - bx0) * 0.064, bold=False)
        dr.text((bx0 + (bx1 - bx0) * (0.052 if dev.is_round else 0.062), y_r1 * SS + rh * SS * 0.06), "date", font=f_lbl, fill=C_INK_SOFT)
        _draw_mini_alarm_icon(dr, bx0 + (bx1 - bx0) * (0.108 if dev.is_round else 0.130), y_r2 * SS + rh * SS * 0.56, (bx1 - bx0) * (0.048 if dev.is_round else 0.055), C_INK)

        im = _add_grain_rgba(im, sigma=1.0, seed=23)
        layers.append(StaticLayer(name="dial", x=0, y=0, image=im.resize((w, h), Image.Resampling.LANCZOS)))
        digs = _render_7seg_digit_sprites(gw, rh, C_INK, pad_x_px=sp)
        # Row 1: Live HH : MM
        layers.append(DigitalNumberLayer(name="hour", source=DataSource.HOUR, x=gx0, y=y_r0, digits=digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        layers.append(DigitalNumberLayer(name="minute", source=DataSource.MINUTE, x=gx_r, y=y_r0, digits=digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        # Row 2: Live DD  MM
        layers.append(DigitalNumberLayer(name="day", source=DataSource.DAY, x=gx0, y=y_r1, digits=digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        layers.append(DigitalNumberLayer(name="month", source=DataSource.MONTH, x=gx_r, y=y_r1, digits=digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        # Row 3: Live Steps (right-aligned cleanly to the exact right ink edge of Row 1 & Row 2!)
        r3_right_x = gx_r + 2 * adv
        layers.append(DigitalNumberLayer(name="steps", source=DataSource.STEPS, x=r3_right_x, y=y_r2, digits=digs, max_digits=4, align=TextAlign.RIGHT, zero_pad=False, spacing=0))

    ir = KlokFaceIR(
        slug="desk_lcd",
        face_id="88260975",
        title="Industrial Digital 1",
        lang="en",
        category="Digital & Calendar",
        strap="cream",
        canvas_width=w,
        canvas_height=h,
        corner_radius=dev.corner_radius,
        background_color=C_SHELL_TOP,
        layers=layers,
    )
    ir.mockup_image = render_ir_mockup(ir, target_shape_mask=dev)
    return ir
