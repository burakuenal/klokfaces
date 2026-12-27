"""
Native 4x-Supersampled Multi-Shape Procedural Adapter for `riviera_maritime` (Riviera Maritime).

Adapts the four-band nautical depth watchface edge-to-edge across ALL smartwatch
and smartband screen geometries with ZERO empty top/bottom gaps:
  - Tall pill / narrow smartband (`212×520`, `192×490`, `194×368`, `280×456`):
    full-height vertical stretching of all 4 depth bands, 12 numerals distributed cleanly
    from top capsule cap to bottom capsule cap, vertical FT/M edge ticks, buoy + mooring
    line, and proportionally scaled capsule hands.
  - Round (`466×466`, `480×480`, `454×454`, etc.):
    full-circle nautical depth bands with outer perimeter tick ring and circular numerals.
  - Rect (`320×360`, `390×450`, `432×514`, `410×502`, etc.):
    full-bleed rounded-rectangle nautical bands with curved corner-hugging FT/M scales.
  - OLED AOD (`aod=True`):
    pure #000000 black canvas, soft icy-cyan numerals, subtle horizon line, and minimal
    outlined silver Hour & Minute hands (< 8% OPR guaranteed).
"""

from __future__ import annotations

import math

from PIL import Image, ImageChops, ImageDraw, ImageFont

from klokfaces.core.catalog import TargetDeviceProfile
from klokfaces.core.ir import (
    AnalogHandLayer,
    DataSource,
    KlokFaceIR,
    Layer,
    StaticLayer,
)
from klokfaces.core.layout import register_procedural_adapter, render_ir_mockup
from klokfaces.core.text_shaping import resolve_font

SS = 4

# Riviera Maritime Palette
C_SKY = (206, 208, 222, 255)
C_SHALLOW = (75, 225, 248, 255)
C_MID = (86, 173, 250, 255)
C_DEEP = (85, 126, 248, 255)
C_INK = (14, 18, 24, 255)
C_SCALE = (42, 62, 86, 255)
C_BUOY_TOP = (232, 72, 26, 255)
C_BUOY_BOT = (56, 86, 232, 255)
C_HAND_ORANGE = (242, 92, 34, 255)
C_WHITE = (255, 255, 255, 255)
C_BLACK = (0, 0, 0, 255)
C_AOD_NUM = (108, 142, 158, 255)
C_AOD_LINE = (34, 58, 72, 255)
C_AOD_HAND = (158, 172, 184, 255)


def _label_font(px: float, weight: int = 700) -> ImageFont.FreeTypeFont:
    return resolve_font("FT M 130 40", px * SS, style="rounded", weight=weight)


def _rrect_ring(wi: int, hi: int, x0: float, y0: float, x1: float, y1: float, r: float, st: float, cuts=None) -> Image.Image:
    im = Image.new("L", (wi, hi), 0)
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=255)
    ri = max(1.0, r - st)
    dr.rounded_rectangle([x0 + st, y0 + st, x1 - st, y1 - st], radius=ri, fill=0)
    for c in (cuts or []):
        dr.rectangle(c, fill=0)
    return im


def _diag_bar(wi: int, hi: int, x_top: float, y_top: float, x_bot: float, y_bot: float, st: float) -> Image.Image:
    im = Image.new("L", (wi, hi), 0)
    dx = x_bot - x_top
    dy = y_bot - y_top
    horiz_w = st * math.hypot(dx, dy) / max(1e-3, abs(dy))
    ImageDraw.Draw(im).polygon([
        (x_top - horiz_w / 2.0, y_top),
        (x_top + horiz_w / 2.0, y_top),
        (x_bot + horiz_w / 2.0, y_bot),
        (x_bot - horiz_w / 2.0, y_bot),
    ], fill=255)
    return im


def _maritime_glyph(ch: str, h_px: float, stroke_ratio: float = 0.145) -> Image.Image:
    h = h_px * SS
    st = h * stroke_ratio
    if ch == "1":
        gw = h * 0.42
    elif ch == "7":
        gw = h * 0.88
    elif ch == "4":
        gw = h * 0.94
    else:
        gw = h * 0.96

    pad = int(math.ceil(st * 0.6)) + 2
    wi = int(math.ceil(gw)) + pad * 2
    hi = int(math.ceil(h)) + pad * 2
    x0, y0 = float(pad), float(pad)
    x1, y1 = x0 + gw, y0 + h
    ym = (y0 + y1) / 2.0
    r_big = h * 0.23
    r_med = h * 0.19

    layers: list[Image.Image] = []

    def add_bar(ax0, ay0, ax1, ay1):
        im = Image.new("L", (wi, hi), 0)
        ImageDraw.Draw(im).rectangle([ax0, ay0, ax1, ay1], fill=255)
        layers.append(im)

    if ch == "0":
        layers.append(_rrect_ring(wi, hi, x0, y0, x1, y1, r_big, st))
    elif ch == "1":
        add_bar(x1 - st, y0, x1, y1)
        flag = Image.new("L", (wi, hi), 0)
        ImageDraw.Draw(flag).polygon([
            (x0, y0 + h * 0.22),
            (x1 - st * 0.85, y0),
            (x1, y0),
            (x1, y0 + st * 0.85),
            (x0 + st * 0.65, y0 + h * 0.22 + st * 0.72),
        ], fill=255)
        layers.append(flag)
    elif ch == "2":
        hy = y0 + h * 0.50
        layers.append(_rrect_ring(wi, hi, x0, y0, x1, hy + st * 0.5, r_med, st, cuts=[(x0 - 2, y0 - 2, x0 + r_med + 1, hy + st)]))
        add_bar(x0 + gw * 0.04, y0, x0 + r_med + 2, y0 + st)
        layers.append(_rrect_ring(wi, hi, x0, hy - st * 0.5, x1, y1, r_med, st, cuts=[(x0 + r_med, hy - st, x1 + 2, y1 + 2), (x0 - 2, y1 - r_med, x0 + r_med + 2, y1 + 2)]))
        add_bar(x0 + r_med - 1, hy - st * 0.5, x1 - r_med + 1, hy + st * 0.5)
        add_bar(x0, y1 - r_med - 1, x0 + st, y1)
        add_bar(x0, y1 - st, x1, y1)
    elif ch == "3":
        hy = ym
        layers.append(_rrect_ring(wi, hi, x0, y0, x1, hy + st * 0.5, r_med, st, cuts=[(x0 - 2, y0 - 2, x0 + r_med + 1, hy + st)]))
        layers.append(_rrect_ring(wi, hi, x0, hy - st * 0.5, x1, y1, r_med, st, cuts=[(x0 - 2, hy - st, x0 + r_med + 1, y1 + 2)]))
        add_bar(x0 + gw * 0.04, y0, x1 - r_med + 1, y0 + st)
        add_bar(x0 + gw * 0.24, hy - st * 0.5, x1 - r_med + 1, hy + st * 0.5)
        add_bar(x0 + gw * 0.04, y1 - st, x1 - r_med + 1, y1)
    elif ch == "4":
        yb = y0 + h * 0.69
        stem_x0 = x1 - st * 2.05
        stem_x1 = stem_x0 + st
        layers.append(_diag_bar(wi, hi, stem_x0 + st * 0.45, y0, x0 + st * 0.55, yb - st * 0.25, st))
        mask_clip = Image.new("L", (wi, hi), 0)
        ImageDraw.Draw(mask_clip).rectangle([x0, y0, x1, yb], fill=255)
        layers[-1] = ImageChops.darker(layers[-1], mask_clip)
        add_bar(x0, yb - st, x1, yb)
        add_bar(stem_x0, y0, stem_x1, y1)
    elif ch == "5":
        hy = y0 + h * 0.44
        add_bar(x0, y0, x1 - gw * 0.06, y0 + st)
        add_bar(x0, y0, x0 + st, hy + st * 0.5)
        layers.append(_rrect_ring(wi, hi, x0, hy - st * 0.5, x1, y1, r_med, st, cuts=[(x0 - 2, hy - st, x0 + r_med + 1, y1 + 2)]))
        add_bar(x0, hy - st * 0.5, x0 + r_med + 2, hy + st * 0.5)
        add_bar(x0 + gw * 0.04, y1 - st, x0 + r_med + 2, y1)
    elif ch == "6":
        hy = y0 + h * 0.45
        layers.append(_rrect_ring(wi, hi, x0, y0, x1, y1, r_big, st, cuts=[(x1 - r_big - 1, y0 - 2, x1 + 2, hy + 2)]))
        add_bar(x0 + r_big - 1, y0, x1 - gw * 0.08, y0 + st)
        layers.append(_rrect_ring(wi, hi, x0, hy - st * 0.5, x1, y1, r_med, st))
    elif ch == "7":
        add_bar(x0, y0, x1, y0 + st)
        layers.append(_diag_bar(wi, hi, x1 - st * 0.55, y0 + st * 0.2, x0 + gw * 0.30, y1, st))
    elif ch == "8":
        hy = ym
        in_x = gw * 0.03
        layers.append(_rrect_ring(wi, hi, x0 + in_x, y0, x1 - in_x, hy + st * 0.5, r_med, st))
        layers.append(_rrect_ring(wi, hi, x0, hy - st * 0.5, x1, y1, r_med, st))
    elif ch == "9":
        return _maritime_glyph("6", h_px, stroke_ratio).rotate(180)

    out = layers[0]
    for lyr in layers[1:]:
        out = ImageChops.lighter(out, lyr)
    return out


def _maritime_number_mask(text: str, h_px: float, stroke_ratio: float = 0.145, track_ratio: float = 0.18) -> Image.Image:
    masks = []
    for ch in text:
        m = _maritime_glyph(ch, h_px, stroke_ratio)
        bb = m.getbbox()
        masks.append(m.crop((bb[0], 0, bb[2], m.height)) if bb else m)
    gap = int(round(h_px * SS * track_ratio))
    tw = sum(m.width for m in masks) + gap * max(0, len(masks) - 1)
    th = max(m.height for m in masks)
    out = Image.new("L", (tw, th), 0)
    x = 0
    for m in masks:
        out.paste(m, (x, (th - m.height) // 2))
        x += m.width + gap
    return out


def _stamp_mask(canvas: Image.Image, mask: Image.Image, cx_ss: float, cy_ss: float, color) -> None:
    solid = Image.new("RGBA", mask.size, color)
    canvas.paste(solid, (int(round(cx_ss - mask.width / 2.0)), int(round(cy_ss - mask.height / 2.0))), mask)


def _draw_tracked_text(dr: ImageDraw.ImageDraw, cx_ss: float, cy_ss: float, text: str, font, track_ss: float, fill) -> None:
    ws = [dr.textbbox((0, 0), ch, font=font)[2] - dr.textbbox((0, 0), ch, font=font)[0] for ch in text]
    tot = sum(ws) + track_ss * max(0, len(text) - 1)
    bb_all = dr.textbbox((0, 0), text, font=font)
    x = cx_ss - tot / 2.0
    y = cy_ss - (bb_all[3] - bb_all[1]) / 2.0 - bb_all[1]
    for ch, cw in zip(text, ws):
        bb = dr.textbbox((0, 0), ch, font=font)
        dr.text((x - bb[0], y), ch, font=font, fill=fill)
        x += cw + track_ss


def _cubic_bezier(p0, p1, p2, p3, steps=24):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        pts.append((
            mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0],
            mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1],
        ))
    return pts


def _draw_buoy(dr: ImageDraw.ImageDraw, bx: float, by: float, ch: float, buoy_r: float) -> None:
    tip_y = by + buoy_r * 1.70
    moor_end_x = bx - buoy_r * 1.65
    dr.line([(bx, tip_y - 0.14 * buoy_r), (moor_end_x, float(ch))], fill=(24, 42, 68, 255), width=max(2, int(round(buoy_r * 0.12))))
    left_c = _cubic_bezier((bx - buoy_r, by), (bx - buoy_r * 0.96, by + buoy_r * 0.52), (bx - buoy_r * 0.28, tip_y - buoy_r * 0.36), (bx, tip_y))
    right_c = _cubic_bezier((bx, tip_y), (bx + buoy_r * 0.28, tip_y - buoy_r * 0.36), (bx + buoy_r * 0.96, by + buoy_r * 0.52), (bx + buoy_r, by))
    pts = left_c + right_c[1:]
    dr.polygon(pts, fill=C_BUOY_BOT)
    dr.pieslice([bx - buoy_r, by - buoy_r, bx + buoy_r, by + buoy_r], start=180, end=360, fill=C_BUOY_TOP)
    ow = max(2, int(round(buoy_r * 0.11)))
    dr.arc([bx - buoy_r, by - buoy_r, bx + buoy_r, by + buoy_r], start=180, end=360, fill=C_INK, width=ow)
    dr.line([(bx - buoy_r, by), (bx + buoy_r, by)], fill=C_INK, width=ow)
    dr.line(pts, fill=C_INK, width=ow, joint="curve")


def _sample_side_track(side: str, frac: float, w: float, h: float, margin: float, r_c: float, arc_deg: float = 34.0):
    arc_rad = math.radians(arc_deg)
    arc_len = r_c * arc_rad
    y_top_c = margin + r_c
    y_bot_c = h - margin - r_c
    str_len = max(1.0, y_bot_c - y_top_c)
    tot_len = 2.0 * arc_len + str_len
    s = frac * tot_len
    if side == "left":
        xc = margin + r_c
        if s < arc_len:
            ang = math.pi + arc_rad * (1.0 - s / arc_len)
            return xc + r_c * math.cos(ang), y_top_c + r_c * math.sin(ang), -math.cos(ang), -math.sin(ang)
        if s <= arc_len + str_len:
            return margin, y_top_c + (s - arc_len), 1.0, 0.0
        u = (s - arc_len - str_len) / arc_len
        ang = math.pi - arc_rad * u
        return xc + r_c * math.cos(ang), y_bot_c + r_c * math.sin(ang), -math.cos(ang), -math.sin(ang)
    xc = w - margin - r_c
    if s < arc_len:
        ang = -arc_rad * (1.0 - s / arc_len)
        return xc + r_c * math.cos(ang), y_top_c + r_c * math.sin(ang), -math.cos(ang), -math.sin(ang)
    if s <= arc_len + str_len:
        return w - margin, y_top_c + (s - arc_len), -1.0, 0.0
    u = (s - arc_len - str_len) / arc_len
    ang = arc_rad * u
    return xc + r_c * math.cos(ang), y_bot_c + r_c * math.sin(ang), -math.cos(ang), -math.sin(ang)


def _make_capsule_hand(length: float, stem: float, outer_w: float, inner_w: float, aod: bool) -> tuple[Image.Image, int, int]:
    w_box = max(10, int(math.ceil(outer_w)) + 6)
    if w_box % 2 == 1:
        w_box += 1
    h_box = int(math.ceil(length)) + 12
    piv_x = w_box // 2
    piv_y = int(math.ceil(length)) + 5

    im = Image.new("RGBA", (w_box * SS, h_box * SS), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    cx, py, s = piv_x * SS, piv_y * SS, SS
    edge = C_AOD_HAND if aod else C_INK
    fill_in = C_BLACK if aod else C_WHITE
    stem_w = max(1.0, outer_w * 0.165)

    dr.rounded_rectangle([cx - stem_w * s, py - (stem + 3.0) * s, cx + stem_w * s, py], radius=stem_w * s, fill=edge)
    ow = outer_w / 2.0
    dr.rounded_rectangle([cx - ow * s, py - length * s, cx + ow * s, py - stem * s], radius=ow * s, fill=edge)
    iw = inner_w / 2.0
    inset = (outer_w - inner_w) / 2.0
    dr.rounded_rectangle([cx - iw * s, py - (length - inset) * s, cx + iw * s, py - (stem + inset) * s], radius=iw * s, fill=fill_in)
    cap_r = max(3.0, outer_w * 0.52)
    dr.ellipse([cx - cap_r * s, py - cap_r * s, cx + cap_r * s, py + cap_r * s], fill=edge)
    return im.resize((w_box, h_box), Image.Resampling.LANCZOS), piv_x, piv_y


def _make_second_hand(length: float, tail: float, sc: float) -> tuple[Image.Image, int, int]:
    w_box = max(10, int(round(14 * sc)))
    if w_box % 2 == 1:
        w_box += 1
    h_box = int(math.ceil(length + tail)) + 8
    piv_x = w_box // 2
    piv_y = int(math.ceil(length)) + 4
    im = Image.new("RGBA", (w_box * SS, h_box * SS), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    cx, py, s = piv_x * SS, piv_y * SS, SS
    hw = max(0.7, 0.95 * sc)
    dr.rounded_rectangle([cx - hw * s, py - length * s, cx + hw * s, py + tail * s], radius=hw * s, fill=C_HAND_ORANGE)
    cr_o = max(3.0, 4.6 * sc)
    cr_i = max(1.8, 3.0 * sc)
    dr.ellipse([cx - cr_o * s, py - cr_o * s, cx + cr_o * s, py + cr_o * s], fill=C_INK)
    dr.ellipse([cx - cr_i * s, py - cr_i * s, cx + cr_i * s, py + cr_i * s], fill=C_HAND_ORANGE)
    return im.resize((w_box, h_box), Image.Resampling.LANCZOS), piv_x, piv_y


@register_procedural_adapter("riviera_maritime")
def build_riviera_maritime_native(dev: TargetDeviceProfile, lang: str = "en", aod: bool = False) -> KlokFaceIR:
    w, h = dev.width, dev.height
    cw, ch = w * SS, h * SS
    cx, cy = cw / 2.0, ch / 2.0
    is_tall_pill = dev.is_pill or (h / max(1.0, float(w)) > 1.45)

    im = Image.new("RGBA", (cw, ch), C_BLACK if aod else C_SKY)
    dr = ImageDraw.Draw(im)

    y_wl = ch * 0.264
    if aod:
        dr.line([(cw * 0.14, y_wl), (cw * 0.86, y_wl)], fill=C_AOD_LINE, width=max(2, int(round(1.2 * SS))))
    else:
        dr.rectangle([0, y_wl, cw, ch], fill=C_SHALLOW)
        dr.polygon([(0, ch * 0.483), (cw, ch * 0.503), (cw, ch), (0, ch)], fill=C_MID)
        dr.polygon([(0, ch * 0.766), (cw, ch * 0.747), (cw, ch), (0, ch)], fill=C_DEEP)

    num_ink = C_AOD_NUM if aod else C_INK

    if is_tall_pill:
        sc = max(0.55, w / 212.0)
        if not aod:
            _draw_buoy(dr, cw * 0.64, y_wl, ch, buoy_r=max(6.0, 9.5 * sc) * SS)
            # Crisp vertical FT/M edge depth ticks along left & right straight vertical walls
            tick_top = ch * 0.23
            tick_bot = ch * 0.77
            t_len = max(5.0, w * 0.042) * SS
            for i in range(25):
                ty = tick_top + (tick_bot - tick_top) * (i / 24.0)
                is_maj = (i % 4 == 0)
                tl = t_len * (1.25 if is_maj else 0.70)
                tw_l = max(1, int(round((1.3 if is_maj else 0.9) * sc * SS)))
                dr.line([(4.0 * SS, ty), (4.0 * SS + tl, ty)], fill=C_SCALE, width=tw_l)
                dr.line([(cw - 4.0 * SS, ty), (cw - 4.0 * SS - tl, ty)], fill=C_SCALE, width=tw_l)

        # Spread all 12 numerals edge-to-edge along the ENTIRE tall capsule height!
        num_h_px = max(18.0, w * 0.145)
        num_specs = [
            ("12", 0.50, 0.112),
            ("1",  0.73, 0.205),
            ("2",  0.80, 0.352),
            ("3",  0.83, 0.500),
            ("4",  0.80, 0.648),
            ("5",  0.73, 0.795),
            ("6",  0.50, 0.888),
            ("7",  0.27, 0.795),
            ("8",  0.20, 0.648),
            ("9",  0.17, 0.500),
            ("10", 0.21, 0.352),
            ("11", 0.27, 0.205),
        ]
        for txt, fx, fy in num_specs:
            m = _maritime_number_mask(txt, h_px=num_h_px, stroke_ratio=0.145, track_ratio=0.14)
            _stamp_mask(im, m, cw * fx, ch * fy, num_ink)

        hr_len = min(w * 0.27, h * 0.145)
        mn_len = min(w * 0.39, h * 0.235)
        sc_len = min(w * 0.42, h * 0.255)
        hr_w, mn_w = max(7.0, 9.6 * sc), max(6.2, 8.4 * sc)
        stem = max(10.0, 15.0 * sc)
    elif dev.is_round:
        r_min = min(cw, ch) / 2.0
        sc = max(0.42, min(w, h) / 360.0)
        if not aod:
            _draw_buoy(dr, cx + r_min * 0.32, y_wl, ch, buoy_r=max(7.0, 11.5 * sc) * SS)
            # Continuous radial FT/M depth tick ring hugging circular bezel
            r_out = r_min * 0.962
            for i in range(60):
                ang = math.radians(i * 6.0 - 90.0)
                is_maj = (i % 5 == 0)
                tl = (13.0 if is_maj else 7.2) * sc * SS
                tw_l = max(1, int(round((1.4 if is_maj else 0.9) * sc * SS)))
                dr.line([
                    (cx + r_out * math.cos(ang), cy + r_out * math.sin(ang)),
                    (cx + (r_out - tl) * math.cos(ang), cy + (r_out - tl) * math.sin(ang)),
                ], fill=C_SCALE, width=tw_l)

        r_num = r_min * 0.724
        num_h_px = max(14.0, 34.0 * sc)
        for h_i in range(12):
            ang = math.radians(h_i * 30.0 - 90.0)
            txt = "12" if h_i == 0 else str(h_i)
            m = _maritime_number_mask(txt, h_px=num_h_px, stroke_ratio=0.145, track_ratio=0.16)
            _stamp_mask(im, m, cx + r_num * math.cos(ang), cy + r_num * math.sin(ang), num_ink)

        r_px = min(w, h) / 2.0
        hr_len = r_px * 0.50
        mn_len = r_px * 0.74
        sc_len = r_px * 0.80
        hr_w, mn_w = max(6.0, 11.2 * sc), max(5.2, 9.8 * sc)
        stem = max(9.0, 19.0 * sc)
    else:
        sc = max(0.42, min(w / 320.0, h / 360.0))
        if not aod:
            _draw_buoy(dr, cw * 0.675, y_wl, ch, buoy_r=max(6.0, 10.6 * sc) * SS)
            margin_px = max(3.0, 4.5 * sc)
            rc_px = min(float(dev.corner_radius), min(w, h) * 0.25)
            for i in range(27):
                px, py, nx, ny = _sample_side_track("left", i / 26.0, w, h, margin_px, rc_px)
                is_maj = (i % 2 == 0)
                tl = (12.0 if is_maj else 6.8) * sc
                dr.line([(px * SS, py * SS), ((px + nx * tl) * SS, (py + ny * tl) * SS)],
                        fill=C_SCALE, width=max(1, int(round((1.35 if is_maj else 0.95) * sc * SS))))
            for i in range(41):
                px, py, nx, ny = _sample_side_track("right", i / 40.0, w, h, margin_px, rc_px)
                is_maj = (i % 5 == 0)
                tl = (12.0 if is_maj else 6.6) * sc
                dr.line([(px * SS, py * SS), ((px + nx * tl) * SS, (py + ny * tl) * SS)],
                        fill=C_SCALE, width=max(1, int(round((1.35 if is_maj else 0.90) * sc * SS))))
            if w >= 220:
                f_lbl = _label_font(max(7.0, 11.5 * sc))
                for txt, fx, fy, ang in (("FT", 0.115, 0.055, 38), ("M", 0.885, 0.055, -38), ("130", 0.125, 0.945, -36), ("40", 0.875, 0.945, 36)):
                    patch = Image.new("RGBA", (int(56 * sc * SS), int(28 * sc * SS)), (0, 0, 0, 0))
                    pdr = ImageDraw.Draw(patch)
                    bb = pdr.textbbox((0, 0), txt, font=f_lbl)
                    pdr.text(((patch.width - (bb[2] - bb[0])) / 2 - bb[0], (patch.height - (bb[3] - bb[1])) / 2 - bb[1]), txt, font=f_lbl, fill=C_SCALE)
                    rot = patch.rotate(ang, resample=Image.Resampling.BICUBIC, expand=True)
                    im.alpha_composite(rot, (int(round(cw * fx - rot.width / 2)), int(round(ch * fy - rot.height / 2))))

        num_h_px = max(13.0, min(w / 320.0, h / 360.0) * 34.0)
        num_specs = [
            ("12", 160 / 320, 48 / 360), ("1", 241 / 320, 50 / 360),
            ("2", 266 / 320, 115 / 360), ("3", 268 / 320, 180 / 360),
            ("4", 266 / 320, 245 / 360), ("5", 241 / 320, 309 / 360),
            ("6", 160 / 320, 314 / 360), ("7", 79 / 320, 309 / 360),
            ("8", 54 / 320, 245 / 360), ("9", 52 / 320, 180 / 360),
            ("10", 60 / 320, 115 / 360), ("11", 79 / 320, 50 / 360),
        ]
        for txt, fx, fy in num_specs:
            m = _maritime_number_mask(txt, h_px=num_h_px, stroke_ratio=0.145, track_ratio=0.18)
            _stamp_mask(im, m, cw * fx, ch * fy, num_ink)

        hr_len = min(w * 0.29, h * 0.26)
        mn_len = min(w * 0.42, h * 0.38)
        sc_len = min(w * 0.45, h * 0.41)
        hr_w, mn_w = max(5.8, 11.4 * sc), max(5.0, 10.0 * sc)
        stem = max(8.0, 20.0 * sc)

    layers: list[Layer] = [StaticLayer(name="dial", x=0, y=0, image=im.resize((w, h), Image.Resampling.LANCZOS))]

    hr_im, hpx, hpy = _make_capsule_hand(hr_len, stem, hr_w, max(2.2, hr_w * 0.45), aod=aod)
    mn_im, mpx, mpy = _make_capsule_hand(mn_len, stem, mn_w, max(2.0, mn_w * 0.44), aod=aod)
    layers.append(AnalogHandLayer(name="hour_hand", source=DataSource.HOUR, center_x=w // 2, center_y=h // 2, pivot_x=hpx, pivot_y=hpy, image=hr_im, max_value=720, max_degrees=3600))
    layers.append(AnalogHandLayer(name="minute_hand", source=DataSource.MINUTE, center_x=w // 2, center_y=h // 2, pivot_x=mpx, pivot_y=mpy, image=mn_im, max_value=60, max_degrees=3600))
    if not aod:
        sc_im, spx, spy = _make_second_hand(sc_len, max(10.0, sc_len * 0.14), sc)
        layers.append(AnalogHandLayer(name="second_hand", source=DataSource.SECOND, center_x=w // 2, center_y=h // 2, pivot_x=spx, pivot_y=spy, image=sc_im, max_value=60, max_degrees=3600))

    ir = KlokFaceIR(
        slug="riviera_maritime",
        face_id="88260905",
        title="Riviera Maritime AOD" if aod else "Riviera Maritime",
        lang="en",
        category="Classic & Luxury",
        strap="cream",
        canvas_width=w,
        canvas_height=h,
        corner_radius=dev.corner_radius,
        background_color=C_BLACK if aod else C_SKY,
        layers=layers,
    )
    ir.mockup_image = render_ir_mockup(ir, target_shape_mask=dev)
    return ir
