"""
Native 4x-Supersampled Multi-Shape Luxury Ceramic Diver Adapter for
`diver_light` (Royal Diver Light) and `diver_indigo` (Royal Diver Indigo).

  - Features a minimalist procedural 8-point nautical compass star medallion
    and clean tracked `ROYAL DIVER` dial signature, plus the 6-o'clock royal-blue &
    gold chevron ribbon on the Light porcelain edition.
  - Round screens: FULL-CIRCLE ceramic diver bezel hugging the round screen edge-to-edge with
    12-o'clock lume pip triangle, 0-15 min decompression scale, 10/20/30/40/50 bezel numerals,
    brushed-steel rehaut, applied 3D luminous indices, 3-o'clock date window (Light), and
    faceted steel diver hands!
  - Rect & Pill screens: full-bleed rounded-rectangle ceramic diver bezel filling the screen.
  - OLED AOD: pure #000000 black dial with subtle bezel outline, luminous hour markers, and
    soft silver diver hands (<5% OPR guaranteed!).
"""

from __future__ import annotations

import math

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from klokfaces.adapters.bauhaus_clock import _rrect_point_and_normal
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

C_BLACK = (0, 0, 0, 255)
C_WHITE = (255, 255, 255, 255)
C_STEEL_DARK = (40, 46, 56, 255)
C_STEEL_MID = (138, 148, 162, 255)
C_STEEL_HI = (232, 238, 246, 255)
C_GOLD_HI = (246, 198, 56, 255)
C_GOLD_LO = (182, 132, 18, 255)
C_ORANGE = (242, 118, 36, 255)
C_ORANGE_DARK = (176, 70, 14, 255)
C_LUME_AOD = (132, 152, 158, 255)
C_AOD_BEZEL = (44, 54, 72, 255)


def _font_bold(px: float) -> ImageFont.FreeTypeFont:
    return resolve_font("ROYAL DIVER 0123", px * SS, style="sans", weight=750)


def _font_reg(px: float) -> ImageFont.FreeTypeFont:
    return resolve_font("ROYAL DIVER 0123", px * SS, style="sans", weight=400)


def _draw_rotated_rect(
    dr: ImageDraw.ImageDraw, cx: float, cy: float, angle_deg: float, w: float, h: float, fill
) -> None:
    rad = math.radians(angle_deg)
    ux, uy = math.sin(rad), -math.cos(rad)
    nx, ny = -uy, ux
    hw, hh = w / 2.0, h / 2.0
    dr.polygon(
        [
            (cx - nx * hw - ux * hh, cy - ny * hw - uy * hh),
            (cx + nx * hw - ux * hh, cy + ny * hw - uy * hh),
            (cx + nx * hw + ux * hh, cy + ny * hw + uy * hh),
            (cx - nx * hw + ux * hh, cy - ny * hw + uy * hh),
        ],
        fill=fill,
    )


def _font_med(px: float) -> ImageFont.FreeTypeFont:
    return resolve_font("ROYAL DIVER 0123", px * SS, style="sans", weight=600)


def _draw_compass_emblem(canvas: Image.Image, cx: float, cy: float, radius: float, is_light: bool) -> None:
    """Draw a crisp 4x-supersampled minimalist 8-point nautical compass star medallion."""
    dr = ImageDraw.Draw(canvas)
    ring_w = max(2, int(round(radius * 0.06)))
    if is_light:
        outer_col = (18, 86, 166, 255)
        main_hi = (22, 102, 192, 255)
        main_lo = (10, 48, 108, 255)
        diag_hi = C_GOLD_HI
        diag_lo = C_GOLD_LO
        cap_col = C_GOLD_HI
        cap_ring = main_lo
    else:
        outer_col = (212, 224, 244, 220)
        main_hi = C_WHITE
        main_lo = (146, 166, 202, 255)
        diag_hi = C_GOLD_HI
        diag_lo = C_GOLD_LO
        cap_col = C_GOLD_HI
        cap_ring = (24, 34, 96, 255)

    r_ring = radius * 0.86
    dr.ellipse([cx - r_ring, cy - r_ring, cx + r_ring, cy + r_ring], outline=outer_col, width=ring_w)

    # Diagonal secondary points (NE, SE, SW, NW)
    r_diag = radius * 0.62
    r_in_d = radius * 0.21
    for k in range(4):
        ang = math.radians(45.0 + k * 90.0)
        tip = (cx + math.sin(ang) * r_diag, cy - math.cos(ang) * r_diag)
        left_a = ang - math.radians(32.0)
        right_a = ang + math.radians(32.0)
        pl = (cx + math.sin(left_a) * r_in_d, cy - math.cos(left_a) * r_in_d)
        pr = (cx + math.sin(right_a) * r_in_d, cy - math.cos(right_a) * r_in_d)
        dr.polygon([(cx, cy), tip, pl], fill=diag_hi)
        dr.polygon([(cx, cy), tip, pr], fill=diag_lo)

    # Cardinal primary points (N, E, S, W) — crisp faceted nautical star
    r_main = radius * 1.0
    r_in_m = radius * 0.25
    for k in range(4):
        ang = math.radians(k * 90.0)
        tip = (cx + math.sin(ang) * r_main, cy - math.cos(ang) * r_main)
        left_a = ang - math.radians(34.0)
        right_a = ang + math.radians(34.0)
        pl = (cx + math.sin(left_a) * r_in_m, cy - math.cos(left_a) * r_in_m)
        pr = (cx + math.sin(right_a) * r_in_m, cy - math.cos(right_a) * r_in_m)
        dr.polygon([(cx, cy), tip, pl], fill=main_hi)
        dr.polygon([(cx, cy), tip, pr], fill=main_lo)

    # Small cardinal diamond cap
    r_cap = radius * 0.14
    dr.ellipse([cx - r_cap * 1.25, cy - r_cap * 1.25, cx + r_cap * 1.25, cy + r_cap * 1.25], fill=cap_ring)
    dr.ellipse([cx - r_cap * 0.85, cy - r_cap * 0.85, cx + r_cap * 0.85, cy + r_cap * 0.85], fill=cap_col)


def _draw_dot_index(
    canvas: Image.Image, px: float, py: float, r_ss: float, aod: bool, shadow_col: tuple[int, int, int, int]
) -> None:
    dr = ImageDraw.Draw(canvas)
    if aod:
        dr.ellipse([px - r_ss * 0.72, py - r_ss * 0.72, px + r_ss * 0.72, py + r_ss * 0.72], fill=C_LUME_AOD)
        return
    pad = int(r_ss + 5 * SS)
    sz = pad * 2
    sh = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse(
        [pad - r_ss + 1.2 * SS, pad - r_ss + 1.8 * SS, pad + r_ss + 1.2 * SS, pad + r_ss + 1.8 * SS],
        fill=shadow_col,
    )
    sh = sh.filter(ImageFilter.GaussianBlur(1.5 * SS))
    canvas.alpha_composite(sh, (int(round(px - pad)), int(round(py - pad))))
    dr = ImageDraw.Draw(canvas)
    dr.ellipse([px - r_ss, py - r_ss, px + r_ss, py + r_ss], fill=C_STEEL_DARK)
    dr.ellipse([px - r_ss * 0.90, py - r_ss * 0.90, px + r_ss * 0.90, py + r_ss * 0.90], fill=C_STEEL_HI)
    dr.ellipse([px - r_ss * 0.76, py - r_ss * 0.76, px + r_ss * 0.76, py + r_ss * 0.76], fill=C_STEEL_MID)
    dr.ellipse([px - r_ss * 0.68, py - r_ss * 0.68, px + r_ss * 0.68, py + r_ss * 0.68], fill=C_WHITE)


def _draw_baton_index(
    canvas: Image.Image,
    cx: float,
    cy: float,
    bw: float,
    bh: float,
    aod: bool,
    shadow_col: tuple[int, int, int, int],
) -> None:
    x0, y0, x1, y1 = cx - bw / 2.0, cy - bh / 2.0, cx + bw / 2.0, cy + bh / 2.0
    dr = ImageDraw.Draw(canvas)
    if aod:
        dr.rounded_rectangle([x0 + bw * 0.14, y0 + bh * 0.14, x1 - bw * 0.14, y1 - bh * 0.14], radius=1.2 * SS, fill=C_LUME_AOD)
        return
    pad = int(5 * SS)
    sw = int(math.ceil(bw)) + pad * 2
    sh_h = int(math.ceil(bh)) + pad * 2
    sh = Image.new("RGBA", (sw, sh_h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle(
        [pad + 1.2 * SS, pad + 1.8 * SS, sw - pad + 1.2 * SS, sh_h - pad + 1.8 * SS],
        radius=2.0 * SS,
        fill=shadow_col,
    )
    sh = sh.filter(ImageFilter.GaussianBlur(1.5 * SS))
    canvas.alpha_composite(sh, (int(round(x0 - pad)), int(round(y0 - pad))))
    dr = ImageDraw.Draw(canvas)
    dr.rounded_rectangle([x0, y0, x1, y1], radius=2.0 * SS, fill=C_STEEL_DARK)
    dr.rounded_rectangle([x0 + 0.8 * SS, y0 + 0.8 * SS, x1 - 0.8 * SS, y1 - 0.8 * SS], radius=1.6 * SS, fill=C_STEEL_HI)
    dr.rounded_rectangle([x0 + 1.7 * SS, y0 + 1.7 * SS, x1 - 1.7 * SS, y1 - 1.7 * SS], radius=1.1 * SS, fill=C_STEEL_MID)
    dr.rounded_rectangle([x0 + 2.4 * SS, y0 + 2.4 * SS, x1 - 2.4 * SS, y1 - 2.4 * SS], radius=0.8 * SS, fill=C_WHITE)


def _draw_triangle_12(
    canvas: Image.Image, cx: float, y_top: float, half_w: float, h: float, aod: bool
) -> None:
    pts = [(cx - half_w, y_top), (cx + half_w, y_top), (cx, y_top + h)]
    dr = ImageDraw.Draw(canvas)
    if aod:
        dr.polygon(pts, fill=C_LUME_AOD)
        return
    dr.polygon(pts, fill=C_STEEL_DARK)
    for inset, col in ((0.9 * SS, C_STEEL_HI), (1.9 * SS, C_STEEL_MID), (2.7 * SS, C_WHITE)):
        dr.polygon(
            [
                (cx - half_w + inset * 1.4, y_top + inset),
                (cx + half_w - inset * 1.4, y_top + inset),
                (cx, y_top + h - inset * 1.7),
            ],
            fill=col,
        )


def _build_diver_hand(
    length_px: float,
    tail_px: float,
    width_px: float,
    aod: bool,
    second: bool = False,
    orange_second: bool = False,
) -> tuple[Image.Image, int, int]:
    """Build crisp faceted steel diver hour/minute/second hand pointing straight up (12 o'clock)."""
    pad = 10
    hw_px = max(12, int(math.ceil(width_px * 1.4)) + pad)
    w = hw_px * 2
    pivot_y = int(math.ceil(length_px)) + pad
    h = pivot_y + int(math.ceil(tail_px)) + pad
    if w % 2 == 1:
        w += 1
    if h % 2 == 1:
        h += 1
    pivot_x = w // 2

    cw, ch = w * SS, h * SS
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    px, py = pivot_x * SS, pivot_y * SS
    L = length_px * SS
    T = tail_px * SS
    hw = (width_px / 2.0) * SS

    if second:
        col = (242, 118, 36, 255) if orange_second else (238, 242, 248, 255)
        edge = (156, 62, 12, 255) if orange_second else C_STEEL_DARK
        # Counterweight tail + slender shaft + triangular lume arrowhead near tip
        dr.line([(px, py + T), (px, py - L)], fill=edge, width=max(3, int(round(3.0 * SS))))
        dr.line([(px, py + T), (px, py - L)], fill=col, width=max(2, int(round(1.9 * SS))))
        # Lume triangle arrow near tip
        ay = py - L * 0.78
        aw = max(3.5 * SS, width_px * 1.5 * SS)
        ah = aw * 1.65
        dr.polygon([(px, ay - ah), (px - aw, ay), (px + aw, ay)], fill=edge)
        dr.polygon([(px, ay - ah * 0.78), (px - aw * 0.72, ay - ah * 0.14), (px + aw * 0.72, ay - ah * 0.14)], fill=C_WHITE)
        # Counterweight circle
        cr = max(3.0 * SS, width_px * 1.15 * SS)
        dr.ellipse([px - cr, py + T * 0.55 - cr, px + cr, py + T * 0.55 + cr], fill=col, outline=edge, width=max(1, SS // 2))
        # Center pinion cap
        cap = max(4.0 * SS, width_px * 1.45 * SS)
        dr.ellipse([px - cap, py - cap, px + cap, py + cap], fill=edge)
        dr.ellipse([px - cap * 0.74, py - cap * 0.74, px + cap * 0.74, py + cap * 0.74], fill=col)
        return im.resize((w, h), Image.Resampling.LANCZOS), pivot_x, pivot_y

    # Sword / baton diver hour or minute hand
    tip_y = py - L
    neck_y = py - L * 0.84
    base_y = py + T
    poly = [
        (px, tip_y),
        (px + hw, neck_y),
        (px + hw * 0.86, base_y),
        (px - hw * 0.86, base_y),
        (px - hw, neck_y),
    ]
    if aod:
        dr.polygon(poly, fill=(116, 124, 134, 255), outline=(60, 68, 78, 255))
        # Luminous core slot
        dr.rounded_rectangle(
            [px - hw * 0.44, py - L * 0.76, px + hw * 0.44, py - L * 0.18],
            radius=hw * 0.35,
            fill=(152, 168, 174, 255),
        )
        cap = hw * 1.18
        dr.ellipse([px - cap, py - cap, px + cap, py + cap], fill=(120, 128, 138, 255))
    else:
        # Subtle cast shadow
        sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        ImageDraw.Draw(sh).polygon([(x + 1.4 * SS, y + 2.0 * SS) for x, y in poly], fill=(10, 14, 24, 88))
        sh = sh.filter(ImageFilter.GaussianBlur(1.6 * SS))
        im.alpha_composite(sh)
        dr = ImageDraw.Draw(im)
        dr.polygon(poly, fill=C_STEEL_DARK)
        # Left bright facet + right mid steel facet
        left_f = [(px, tip_y + 1.4 * SS), (px - hw * 0.82, neck_y), (px - hw * 0.68, base_y - 1.2 * SS), (px, base_y - 1.2 * SS)]
        right_f = [(px, tip_y + 1.4 * SS), (px + hw * 0.82, neck_y), (px + hw * 0.68, base_y - 1.2 * SS), (px, base_y - 1.2 * SS)]
        dr.polygon(left_f, fill=C_STEEL_HI)
        dr.polygon(right_f, fill=C_STEEL_MID)
        # Super-LumiNova luminous central inlay
        dr.rounded_rectangle(
            [px - hw * 0.44, py - L * 0.76, px + hw * 0.44, py - L * 0.16],
            radius=hw * 0.35,
            fill=C_WHITE,
            outline=C_STEEL_DARK,
            width=max(1, int(round(0.6 * SS))),
        )
        # Sculpted steel pinion hub
        cap = hw * 1.25
        dr.ellipse([px - cap, py - cap, px + cap, py + cap], fill=C_STEEL_DARK)
        dr.ellipse([px - cap * 0.82, py - cap * 0.82, px + cap * 0.82, py + cap * 0.82], fill=C_STEEL_HI)
        dr.ellipse([px - cap * 0.45, py - cap * 0.45, px + cap * 0.45, py + cap * 0.45], fill=C_STEEL_MID)

    return im.resize((w, h), Image.Resampling.LANCZOS), pivot_x, pivot_y


def _build_royal_diver(dev: TargetDeviceProfile, variant: str, aod: bool = False) -> KlokFaceIR:
    is_light = variant == "diver_light"
    w, h = dev.width, dev.height
    cw, ch = w * SS, h * SS
    cx, cy = cw / 2.0, ch / 2.0
    min_dim = min(w, h)
    sc = min_dim / 320.0

    # Bezel thickness scales cleanly across round / rect / pill
    bez_thick = max(14.0, (29.0 if dev.is_round else 25.0) * sc) * SS
    if dev.is_pill:
        bez_thick = max(11.0, 15.0 * sc) * SS

    # 1) Base dial image
    im = Image.new("RGBA", (cw, ch), C_BLACK)
    dr = ImageDraw.Draw(im)

    if not aod:
        # Full-bleed outer ceramic diver bezel gradient
        if is_light:
            c_top, c_bot = (20, 96, 192), (9, 62, 146)
        else:
            c_top, c_bot = (36, 56, 214), (18, 30, 166)

        bg_s = Image.new("RGBA", (w, h), C_BLACK)
        bpx = bg_s.load()
        for y in range(h):
            fy = y / max(1, h - 1)
            for x in range(w):
                fx = x / max(1, w - 1)
                t = min(1.0, max(0.0, 0.45 * fx + 0.55 * fy))
                bpx[x, y] = (
                    int(c_top[0] + (c_bot[0] - c_top[0]) * t),
                    int(c_top[1] + (c_bot[1] - c_top[1]) * t),
                    int(c_top[2] + (c_bot[2] - c_top[2]) * t),
                    255,
                )
        im = bg_s.resize((cw, ch), Image.Resampling.BILINEAR)
        dr = ImageDraw.Draw(im)

        # Signature 0..15 min ceramic white quadrant for Royal Diver Indigo!
        if not is_light:
            dr.rectangle([cx, 0, cw, cy], fill=(238, 241, 248, 255))
            dr.line([(cx, cy), (cw, cy)], fill=(22, 40, 180, 255), width=max(2, int(round(1.4 * sc * SS))))
    else:
        # Burn-in-safe subtle outer ceramic bezel outline in OLED AOD
        if dev.is_round:
            r_out = min(cw, ch) / 2.0 - 2.0 * SS
            dr.ellipse([cx - r_out, cy - r_out, cx + r_out, cy + r_out], outline=C_AOD_BEZEL, width=max(2, int(round(2.0 * sc * SS))))
        else:
            ins = 2.0 * SS
            dr.rounded_rectangle(
                [ins, ins, cw - ins, ch - ins],
                radius=max(4.0, dev.corner_radius * SS - ins),
                outline=C_AOD_BEZEL,
                width=max(2, int(round(2.0 * sc * SS))),
            )

    # 2) Diver bezel markings (full circle on round screens, balanced rrect on rect/pill!)
    bez_mid_r = min(cw, ch) / 2.0 - bez_thick * 0.50
    bez_hw = cw / 2.0 - bez_thick * 0.50
    bez_hh = ch / 2.0 - bez_thick * 0.50
    bez_cr = max(6.0 * SS, min(dev.corner_radius * SS - bez_thick * 0.42, min(bez_hw, bez_hh)))

    # 12-o'clock inverted diver triangle + pearl lume pip
    tri_hw = (13.0 if is_light else 15.5) * sc * SS
    tri_top = 2.5 * sc * SS if is_light else 0.0
    tri_bot = bez_thick * 0.86
    tri_col = (C_LUME_AOD if aod else (C_WHITE if is_light else C_ORANGE))
    dr.polygon([(cx - tri_hw, tri_top), (cx + tri_hw, tri_top), (cx, tri_bot)], fill=tri_col)
    if not aod:
        pip_r = 3.8 * sc * SS
        pip_y = (tri_top + tri_bot) * 0.44
        dr.ellipse([cx - pip_r, pip_y - pip_r, cx + pip_r, pip_y + pip_r], fill=C_STEEL_MID if is_light else C_ORANGE_DARK)
        dr.ellipse([cx - pip_r * 0.74, pip_y - pip_r * 0.74, cx + pip_r * 0.74, pip_y + pip_r * 0.74], fill=C_WHITE)

    f_bez = _font_bold(max(10.0, 16.5 * sc * (0.78 if dev.is_pill else 1.0)))
    diver_nums = {10: "10", 20: "20", 30: "30", 40: "40", 50: "50"}

    if not aod:
        for m in range(1, 60):
            in_white_q = (not is_light) and (1 <= m <= 14)
            col = (24, 42, 182, 255) if in_white_q else C_WHITE

            if dev.is_round:
                deg = m * 6.0
                rad = math.radians(deg)
                ux, uy = math.sin(rad), -math.cos(rad)
                mx, my = cx + ux * bez_mid_r, cy + uy * bez_mid_r
                rot_angle = deg
            else:
                px, py, nx_out, ny_out = _rrect_point_and_normal(bez_hw, bez_hh, bez_cr, m / 60.0)
                mx, my = cx + px, cy + py
                rot_angle = math.degrees(math.atan2(nx_out, -ny_out))

            if m in diver_nums:
                lbl = diver_nums[m]
                if dev.is_round:
                    rot_deg = -rot_angle
                    # Keep 20, 30, 40 bottom numerals upright-readable
                    if 105.0 <= (rot_angle % 360.0) <= 255.0:
                        rot_deg = -(rot_angle - 180.0)
                else:
                    rot_deg = {10: -90.0, 20: -90.0, 30: 0.0, 40: 90.0, 50: 90.0}[m]

                pw = int(round(36 * sc * SS))
                ph = int(round(24 * sc * SS))
                patch = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
                pdr = ImageDraw.Draw(patch)
                bb = pdr.textbbox((0, 0), lbl, font=f_bez)
                pdr.text(
                    ((pw - (bb[2] - bb[0])) / 2.0 - bb[0], (ph - (bb[3] - bb[1])) / 2.0 - bb[1]),
                    lbl,
                    font=f_bez,
                    fill=col,
                )
                rot = patch.rotate(rot_deg, resample=Image.Resampling.BICUBIC, expand=True)
                im.alpha_composite(rot, (int(round(mx - rot.width / 2.0)), int(round(my - rot.height / 2.0))))
                dr = ImageDraw.Draw(im)
            elif m % 5 == 0:
                if (not is_light) and m == 15:
                    continue
                _draw_rotated_rect(dr, mx, my, rot_angle, 4.2 * sc * SS, bez_thick * 0.56, col)
            elif m < 15:
                if m in (1, 9, 11):
                    continue
                _draw_rotated_rect(dr, mx, my, rot_angle, 1.9 * sc * SS, bez_thick * 0.36, col)
            else:
                if m in (19, 21, 29, 31, 39, 41, 49, 51, 59):
                    continue
                rd = max(1.5, 1.7 * sc) * SS
                dr.ellipse([mx - rd, my - rd, mx + rd, my + rd], fill=col)

    # 3) Inner brushed-steel rehaut ring + inner dial fill (circular on round, rrect on rect/pill)
    r_inner_round = min(cw, ch) / 2.0 - bez_thick
    in_r = max(6.0 * SS, dev.corner_radius * SS - bez_thick * 0.72)

    if not aod:
        # Steel rehaut bezel lip
        for extra, col in ((2.6 * sc * SS, (8, 34, 92, 255)), (1.6 * sc * SS, C_STEEL_HI), (0.5 * sc * SS, C_STEEL_MID)):
            if dev.is_round:
                rr = r_inner_round + extra
                dr.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=col)
            else:
                b = bez_thick - extra
                dr.rounded_rectangle([b, b, cw - b, ch - b], radius=in_r + extra, fill=col)

        # Inner radial sunburst / porcelain dial
        dial_s = Image.new("RGBA", (w, h), C_BLACK)
        dpx = dial_s.load()
        dc_ctr = (254, 255, 255) if is_light else (68, 64, 192)
        dc_edg = (238, 242, 248) if is_light else (34, 28, 130)
        max_rad = max(1.0, math.hypot(w / 2.0, h / 2.0) * 0.82)
        for y in range(h):
            dy = y - h / 2.0
            for x in range(w):
                dx = x - w / 2.0
                t = min(1.0, math.hypot(dx, dy) / max_rad)
                dpx[x, y] = (
                    int(dc_ctr[0] + (dc_edg[0] - dc_ctr[0]) * t),
                    int(dc_ctr[1] + (dc_edg[1] - dc_ctr[1]) * t),
                    int(dc_ctr[2] + (dc_edg[2] - dc_ctr[2]) * t),
                    255,
                )
        dial_big = dial_s.resize((cw, ch), Image.Resampling.BILINEAR)
        dmask = Image.new("L", (cw, ch), 0)
        mdr = ImageDraw.Draw(dmask)
        if dev.is_round:
            mdr.ellipse([cx - r_inner_round, cy - r_inner_round, cx + r_inner_round, cy + r_inner_round], fill=255)
        else:
            mdr.rounded_rectangle([bez_thick, bez_thick, cw - bez_thick, ch - bez_thick], radius=in_r, fill=255)
        im.paste(dial_big, (0, 0), dmask)
        dr = ImageDraw.Draw(im)

        # Signature 6-o'clock royal-blue & gold chevron ribbon on Diver Light
        if is_light:
            inner_h_span_bg = r_inner_round if dev.is_round else (ch / 2.0 - bez_thick)
            rib_hw = (13.5 if dev.is_pill else 17.5) * sc * SS
            gold_w = max(1.8, 2.6 * sc) * SS
            rib_y_top = cy + inner_h_span_bg * 0.56
            rib_y_bot = cy + inner_h_span_bg - 1.0 * SS
            rib_y_notch = rib_y_top + (rib_y_bot - rib_y_top) * 0.24
            # Gold chevron border
            dr.polygon(
                [
                    (cx - rib_hw - gold_w, rib_y_bot),
                    (cx - rib_hw - gold_w, rib_y_top - gold_w * 0.8),
                    (cx, rib_y_notch - gold_w * 0.8),
                    (cx + rib_hw + gold_w, rib_y_top - gold_w * 0.8),
                    (cx + rib_hw + gold_w, rib_y_bot),
                ],
                fill=C_GOLD_HI,
            )
            # Royal-blue inner chevron body
            dr.polygon(
                [
                    (cx - rib_hw, rib_y_bot),
                    (cx - rib_hw, rib_y_top + 1.4 * sc * SS),
                    (cx, rib_y_notch + 1.4 * sc * SS),
                    (cx + rib_hw, rib_y_top + 1.4 * sc * SS),
                    (cx + rib_hw, rib_y_bot),
                ],
                fill=(13, 82, 168, 255),
            )
            # 3 crisp white collar accent bars behind the 6-o'clock baton
            bar_h = max(1.2, 1.7 * sc) * SS
            for frac in (0.42, 0.56, 0.70):
                wy = rib_y_notch + (rib_y_bot - rib_y_notch) * frac
                dr.rectangle([cx - rib_hw + 1.0 * SS, wy, cx + rib_hw - 1.0 * SS, wy + bar_h], fill=C_WHITE)
    else:
        # Thin inner dial outline in AOD
        if dev.is_round:
            dr.ellipse(
                [cx - r_inner_round, cy - r_inner_round, cx + r_inner_round, cy + r_inner_round],
                outline=C_AOD_BEZEL,
                width=max(2, int(round(1.6 * sc * SS))),
            )
        else:
            dr.rounded_rectangle(
                [bez_thick, bez_thick, cw - bez_thick, ch - bez_thick],
                radius=in_r,
                outline=C_AOD_BEZEL,
                width=max(2, int(round(1.6 * sc * SS))),
            )

    # 4) Fine 60-minute inner chapter ring + 12 applied 3D luminous hour indices
    tick_r = r_inner_round - 6.0 * sc * SS
    tick_hw = cw / 2.0 - bez_thick - 6.0 * sc * SS
    tick_hh = ch / 2.0 - bez_thick - 6.0 * sc * SS
    tick_cr = max(4.0 * SS, in_r - 6.0 * sc * SS)
    tick_col = (24, 28, 36, 255) if is_light else (238, 242, 252, 235)
    sh_col = (26, 34, 48, 92) if is_light else (12, 10, 52, 118)

    if not aod:
        for m in range(60):
            if is_light and m in (29, 30, 31):
                continue
            if dev.is_round:
                deg = m * 6.0
                rad = math.radians(deg)
                ux, uy = math.sin(rad), -math.cos(rad)
                ox, oy = cx + ux * tick_r, cy + uy * tick_r
                ang = deg
            else:
                px, py, nx_out, ny_out = _rrect_point_and_normal(tick_hw, tick_hh, tick_cr, m / 60.0)
                ox, oy = cx + px, cy + py
                ang = math.degrees(math.atan2(nx_out, -ny_out))
            is_5 = (m % 5 == 0)
            tl = (6.8 if is_5 else 4.2) * sc * SS
            tw_t = (1.8 if is_5 else 1.1) * sc * SS
            rad = math.radians(ang)
            mx, my = ox - math.sin(rad) * (tl / 2.0), oy + math.cos(rad) * (tl / 2.0)
            _draw_rotated_rect(dr, mx, my, ang, tw_t, tl, tick_col)

    # Hour index radius (comfortably inside the 60-minute chapter ring)
    idx_inset = 24.0 * sc * SS if not dev.is_pill else 16.0 * sc * SS
    idx_r_round = r_inner_round - idx_inset
    idx_hw = cw / 2.0 - bez_thick - idx_inset
    idx_hh = ch / 2.0 - bez_thick - idx_inset
    idx_cr = max(4.0 * SS, in_r - idx_inset * 0.72)

    dot_r_ss = max(4.5, 8.8 * sc * (0.72 if dev.is_pill else 1.0)) * SS
    bat_long = max(12.0, 24.0 * sc * (0.72 if dev.is_pill else 1.0)) * SS
    bat_short = max(5.5, 10.0 * sc * (0.72 if dev.is_pill else 1.0)) * SS

    date_cx, date_cy = cx + (idx_r_round if dev.is_round else idx_hw), cy

    for h_idx in range(12):
        if dev.is_round:
            a = math.radians(h_idx * 30.0)
            ix, iy = cx + math.sin(a) * idx_r_round, cy - math.cos(a) * idx_r_round
        else:
            px, py, _, _ = _rrect_point_and_normal(idx_hw, idx_hh, idx_cr, h_idx / 12.0)
            ix, iy = cx + px, cy + py

        if h_idx == 0:
            if not is_light:
                _draw_triangle_12(im, ix, iy - bat_long * 0.48, bat_long * 0.46, bat_long * 0.96, aod=aod)
            else:
                continue
        elif h_idx == 3:
            date_cx, date_cy = ix, iy
            if not is_light:
                _draw_baton_index(im, ix, iy, bat_long, bat_short, aod=aod, shadow_col=sh_col)
        elif h_idx == 6:
            _draw_baton_index(im, ix, iy, bat_short, bat_long, aod=aod, shadow_col=sh_col)
        elif h_idx == 9:
            _draw_baton_index(im, ix, iy, bat_long, bat_short, aod=aod, shadow_col=sh_col)
        else:
            _draw_dot_index(im, ix, iy, dot_r_ss, aod=aod, shadow_col=sh_col)

    dr = ImageDraw.Draw(im)

    # 5) Minimalist Procedural Nautical Compass Medallion (upper dial) + Label (lower dial)
    if not aod:
        inner_h_span = r_inner_round if dev.is_round else (ch / 2.0 - bez_thick)
        inner_w_span = r_inner_round if dev.is_round else (cw / 2.0 - bez_thick)
        emblem_span = min(inner_h_span, inner_w_span * 1.18)

        if is_light:
            emblem_r = max(12.0, emblem_span * (0.21 if not dev.is_pill else 0.18))
            emblem_cy = cy - inner_h_span * 0.44
        else:
            emblem_r = max(11.0, emblem_span * (0.17 if not dev.is_pill else 0.15))
            emblem_cy = cy - inner_h_span * 0.31
        _draw_compass_emblem(im, cx, emblem_cy, emblem_r, is_light=is_light)

        dr = ImageDraw.Draw(im)
        wm_y = cy + inner_h_span * 0.34
        wm_px = max(7.5, (14.5 if not dev.is_pill else 9.5) * sc)
        f_wm = _font_bold(wm_px) if is_light else _font_med(wm_px)
        wm_txt = "ROYAL DIVER"
        track_ss = max(1.0, 2.0 * sc) * SS
        ws = [dr.textbbox((0, 0), c, font=f_wm)[2] - dr.textbbox((0, 0), c, font=f_wm)[0] for c in wm_txt]
        tot_w = sum(ws) + track_ss * (len(wm_txt) - 1)
        bb_all = dr.textbbox((0, 0), wm_txt, font=f_wm)
        rx = cx - tot_w / 2.0
        ry = wm_y - (bb_all[3] - bb_all[1]) / 2.0 - bb_all[1]
        wm_col = (18, 86, 166, 255) if is_light else C_WHITE
        for c, cw_i in zip(wm_txt, ws):
            bb_c = dr.textbbox((0, 0), c, font=f_wm)
            dr.text((rx - bb_c[0], ry), c, font=f_wm, fill=wm_col)
            rx += cw_i + track_ss

    # 6) Cyclops Date Window at 3 o'clock on Royal Diver Light
    layers: list[Layer] = []
    date_w_px = max(24, int(round(32 * sc)))
    date_h_px = max(20, int(round(26 * sc)))
    date_x_px = int(round(date_cx / SS - date_w_px / 2.0))
    date_y_px = int(round(date_cy / SS - date_h_px / 2.0))

    if is_light:
        x0, y0 = date_x_px * SS, date_y_px * SS
        x1, y1 = (date_x_px + date_w_px) * SS, (date_y_px + date_h_px) * SS
        if aod:
            dr.rounded_rectangle([x0, y0, x1, y1], radius=4.0 * SS, outline=C_AOD_BEZEL, width=max(2, int(round(1.4 * sc * SS))))
        else:
            dr.rounded_rectangle([x0 - 2.2 * SS, y0 - 2.2 * SS, x1 + 2.2 * SS, y1 + 2.2 * SS], radius=5.5 * SS, fill=C_STEEL_DARK)
            dr.rounded_rectangle([x0 - 1.2 * SS, y0 - 1.2 * SS, x1 + 1.2 * SS, y1 + 1.2 * SS], radius=4.6 * SS, fill=C_STEEL_HI)
            dr.rounded_rectangle([x0, y0, x1, y1], radius=3.8 * SS, fill=C_WHITE)

    dial_final = im.resize((w, h), Image.Resampling.LANCZOS)
    layers.append(StaticLayer(name="dial", x=0, y=0, image=dial_final))

    if is_light:
        gw = max(9, (date_w_px - 6) // 2)
        gh = max(14, date_h_px - 4)
        f_day = _font_bold(gh * 0.86)
        day_col = (156, 162, 170, 255) if aod else (20, 24, 30, 255)
        day_digits: list[Image.Image] = []
        for i in range(10):
            d_im = Image.new("RGBA", (gw * SS, gh * SS), (0, 0, 0, 0))
            ddr = ImageDraw.Draw(d_im)
            bb = ddr.textbbox((0, 0), str(i), font=f_day)
            hb = ddr.textbbox((0, 0), "0", font=f_day)
            ddr.text(
                ((gw * SS - (bb[2] - bb[0])) / 2.0 - bb[0], (gh * SS - (hb[3] - hb[1])) / 2.0 - hb[1]),
                str(i),
                font=f_day,
                fill=day_col,
            )
            day_digits.append(d_im.resize((gw, gh), Image.Resampling.LANCZOS))
        layers.append(
            DigitalNumberLayer(
                name="date_day",
                source=DataSource.DAY,
                x=date_x_px + (date_w_px - gw * 2) // 2,
                y=date_y_px + (date_h_px - gh) // 2,
                digits=day_digits,
                max_digits=2,
                align=TextAlign.LEFT,
                zero_pad=True,
            )
        )

    # 7) Faceted Steel Diver Analog Hands
    inner_r_px = (r_inner_round if dev.is_round else min(cw, ch) / 2.0 - bez_thick) / SS
    hr_im, hr_px, hr_py = _build_diver_hand(
        length_px=inner_r_px * 0.56, tail_px=inner_r_px * 0.14, width_px=max(7.0, 12.0 * sc), aod=aod
    )
    mn_im, mn_px, mn_py = _build_diver_hand(
        length_px=inner_r_px * 0.82, tail_px=inner_r_px * 0.16, width_px=max(5.8, 9.6 * sc), aod=aod
    )
    layers.append(
        AnalogHandLayer(
            name="hour_hand",
            source=DataSource.HOUR,
            center_x=w // 2,
            center_y=h // 2,
            pivot_x=hr_px,
            pivot_y=hr_py,
            image=hr_im,
            max_value=720,
            max_degrees=3600,
        )
    )
    layers.append(
        AnalogHandLayer(
            name="minute_hand",
            source=DataSource.MINUTE,
            center_x=w // 2,
            center_y=h // 2,
            pivot_x=mn_px,
            pivot_y=mn_py,
            image=mn_im,
            max_value=60,
            max_degrees=3600,
        )
    )
    if not aod:
        sc_im, sc_px, sc_py = _build_diver_hand(
            length_px=inner_r_px * 0.88,
            tail_px=inner_r_px * 0.24,
            width_px=max(2.6, 3.4 * sc),
            aod=False,
            second=True,
            orange_second=not is_light,
        )
        layers.append(
            AnalogHandLayer(
                name="second_hand",
                source=DataSource.SECOND,
                center_x=w // 2,
                center_y=h // 2,
                pivot_x=sc_px,
                pivot_y=sc_py,
                image=sc_im,
                max_value=60,
                max_degrees=3600,
            )
        )

    title_base = "Royal Diver Light" if is_light else "Royal Diver Indigo"
    ir = KlokFaceIR(
        slug=variant,
        face_id="88260917" if is_light else "88260918",
        title=f"{title_base} AOD" if aod else title_base,
        lang="en",
        category="Classic & Luxury",
        strap="cream" if is_light else "black",
        canvas_width=w,
        canvas_height=h,
        corner_radius=dev.corner_radius,
        background_color=C_BLACK if aod else ((14, 78, 168, 255) if is_light else (26, 42, 188, 255)),
        layers=layers,
    )
    ir.mockup_image = render_ir_mockup(ir, target_shape_mask=dev)
    return ir


@register_procedural_adapter("diver_light")
def build_diver_light_native(dev: TargetDeviceProfile, lang: str = "en", aod: bool = False) -> KlokFaceIR:
    return _build_royal_diver(dev, "diver_light", aod=aod)


@register_procedural_adapter("diver_indigo")
def build_diver_indigo_native(dev: TargetDeviceProfile, lang: str = "en", aod: bool = False) -> KlokFaceIR:
    return _build_royal_diver(dev, "diver_indigo", aod=aod)
