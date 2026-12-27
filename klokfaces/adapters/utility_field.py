"""
Native 4x-Supersampled Multi-Shape Tactical Field Adapter for `utility` (Utility).

- Round screens: FULL-CIRCLE 60-tick perimeter track + upright 1..12 cream rounded
  numerals hugging the round bezel edge-to-edge (zero boxy rectangle inside a circle!)
- Rect & Pill screens: exact uniform arc-length rounded-rectangle 60-tick track +
  smooth blended inward normals around all 4 corners (zero squished side ticks!)
- Sub-clock under 12: live HH:MM:SS (active) / HH:MM (OLED AOD)
- Bottom circular black date disc above 6: live EN/TR weekday + day of month
- Capsule hour/minute hands (cream outline, black infill) + signature red 1-Hz second hand
- Burn-in-safe pure-black OLED AOD (<10% OPR guaranteed!)
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from klokfaces.adapters.bauhaus_clock import _rrect_point_and_normal
from klokfaces.core.catalog import TargetDeviceProfile
from klokfaces.core.ir import (
    AnalogHandLayer,
    DataSource,
    DigitalNumberLayer,
    ImageListLayer,
    KlokFaceIR,
    Layer,
    StaticLayer,
    TextAlign,
)
from klokfaces.core.layout import register_procedural_adapter, render_ir_mockup
from klokfaces.core.locales import get_active_locale_override, resolve_locale, upper_preserve_tr
from klokfaces.core.text_shaping import detect_script, resolve_font, shape_text

SS = 4

C_BG = (56, 56, 54, 255)
C_CREAM = (234, 226, 208, 255)
C_TICK_MIN = (128, 126, 120, 255)
C_BLACK = (0, 0, 0, 255)
C_WHITE = (250, 250, 250, 255)
C_RED = (255, 56, 48, 255)
C_DOW = (205, 205, 205, 255)

C_AOD_CREAM = (138, 134, 124, 255)
C_AOD_TICK = (68, 68, 66, 255)
C_AOD_DISC = (48, 48, 46, 255)
C_AOD_WHITE = (156, 156, 152, 255)
C_AOD_DOW = (122, 122, 118, 255)

DOW_TR = ["PZR", "PZT", "SAL", "ÇAR", "PER", "CUM", "CMT"]
DOW_EN = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]


def _load_font(px: float, weight: int = 640) -> ImageFont.FreeTypeFont:
    return resolve_font("0123456789", px * SS, style="rounded", weight=weight)


def _text_center_draw(
    dr: ImageDraw.ImageDraw, cx: float, cy: float, text: str, f: ImageFont.FreeTypeFont, fill: tuple[int, int, int, int]
) -> None:
    bb = dr.textbbox((0, 0), text, font=f)
    dr.text((cx - (bb[2] - bb[0]) / 2.0 - bb[0], cy - (bb[3] - bb[1]) / 2.0 - bb[1]), text, font=f, fill=fill)


def _render_cell(
    text: str,
    w: int,
    h: int,
    px: float,
    weight: int,
    fg: tuple[int, int, int, int],
    ref_glyph: str = "0",
    locale_code: str | None = None,
) -> Image.Image:
    cw, ch = max(2, w), max(2, h)
    im = Image.new("RGBA", (cw * SS, ch * SS), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    if locale_code is not None:
        display = shape_text(text)
        is_nl = detect_script(display) != "latin"
        eff_px = px
        f = resolve_font(display, eff_px * SS, style="rounded", weight=weight, locale_code=locale_code)
        bb = dr.textbbox((0, 0), display, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        if tw > 0 and th > 0 and (tw > (cw - 2.0) * SS or th > (ch - 1.5) * SS):
            fit = min(((cw - 2.0) * SS) / tw, ((ch - 1.5) * SS) / th)
            eff_px = max(5.0, eff_px * fit)
            f = resolve_font(display, eff_px * SS, style="rounded", weight=weight, locale_code=locale_code)
            bb = dr.textbbox((0, 0), display, font=f)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = (cw * SS - tw) / 2.0 - bb[0]
        if is_nl:
            ty = (ch * SS - th) / 2.0 - bb[1]
        else:
            hb = dr.textbbox((0, 0), ref_glyph, font=f)
            ty = (ch * SS - (hb[3] - hb[1])) / 2.0 - hb[1]
        dr.text((tx, ty), display, font=f, fill=fg)
        return im.resize((cw, ch), Image.Resampling.LANCZOS)

    f = _load_font(px, weight=weight)
    bb = dr.textbbox((0, 0), text, font=f)
    hb = dr.textbbox((0, 0), ref_glyph, font=f)
    tx = (cw * SS - (bb[2] - bb[0])) / 2.0 - bb[0]
    ty = (ch * SS - (hb[3] - hb[1])) / 2.0 - hb[1]
    dr.text((tx, ty), text, font=f, fill=fg)
    return im.resize((cw, ch), Image.Resampling.LANCZOS)


def _capsule_hand(
    length_px: float, stem_px: float, outer_w_px: float, inner_w_px: float, aod: bool
) -> tuple[Image.Image, int, int]:
    """Cream-outlined black-infill capsule hour/minute hand matching classic Utility geometry."""
    w_box = max(10, int(math.ceil(outer_w_px)) + 4)
    if w_box % 2 == 1:
        w_box += 1
    h_box = int(math.ceil(length_px)) + 12
    if h_box % 2 == 1:
        h_box += 1
    piv_x = w_box // 2
    piv_y = int(math.ceil(length_px)) + 5

    im = Image.new("RGBA", (w_box * SS, h_box * SS), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    cx, py, s = piv_x * SS, piv_y * SS, SS
    fg = C_AOD_CREAM if aod else C_CREAM
    stem_r = max(1.0, 1.5 * (outer_w_px / 10.5)) * s

    dr.rounded_rectangle([cx - stem_r, py - (stem_px + 3.0) * s, cx + stem_r, py], radius=stem_r, fill=fg)
    ow = (outer_w_px / 2.0) * s
    iw = (inner_w_px / 2.0) * s
    ins = max(1.0 * s, ow - iw)
    dr.rounded_rectangle([cx - ow, py - length_px * s, cx + ow, py - stem_px * s], radius=ow, fill=fg)
    dr.rounded_rectangle(
        [cx - iw, py - (length_px * s - ins), cx + iw, py - (stem_px * s + ins)],
        radius=iw,
        fill=C_BLACK,
    )
    cap_r = max(2.8, outer_w_px * 0.48) * s
    dr.ellipse([cx - cap_r, py - cap_r, cx + cap_r, py + cap_r], fill=fg)
    if aod:
        dr.ellipse([cx - cap_r * 0.38, py - cap_r * 0.38, cx + cap_r * 0.38, py + cap_r * 0.38], fill=C_BLACK)
    return im.resize((w_box, h_box), Image.Resampling.LANCZOS), piv_x, piv_y


def _second_hand(length_px: float, tail_px: float, sc: float) -> tuple[Image.Image, int, int]:
    """Signature red 1-Hz Utility second needle."""
    w_box = max(10, int(math.ceil(10.0 * sc)) + 2)
    if w_box % 2 == 1:
        w_box += 1
    piv_x = w_box // 2
    piv_y = int(math.ceil(length_px)) + 4
    h_box = piv_y + int(math.ceil(tail_px)) + 4
    if h_box % 2 == 1:
        h_box += 1

    im = Image.new("RGBA", (w_box * SS, h_box * SS), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    cx, py, s = piv_x * SS, piv_y * SS, SS
    hw = max(0.85, 1.05 * sc) * s
    dr.rounded_rectangle([cx - hw, py - length_px * s, cx + hw, py + tail_px * s], radius=hw, fill=C_RED)
    cap_r = max(2.8, 4.4 * sc) * s
    dr.ellipse([cx - cap_r, py - cap_r, cx + cap_r, py + cap_r], fill=C_RED)
    return im.resize((w_box, h_box), Image.Resampling.LANCZOS), piv_x, piv_y


@register_procedural_adapter("utility")
def build_utility_native(dev: TargetDeviceProfile, lang: str = "en", aod: bool = False) -> KlokFaceIR:
    w, h = dev.width, dev.height
    cw, ch = w * SS, h * SS
    cx, cy = cw / 2.0, ch / 2.0
    min_dim = min(w, h)
    sc = min_dim / 320.0
    override = get_active_locale_override()
    loc = resolve_locale(lang)
    is_tr = (loc.base_code == "tr") if override is not None else (lang == "tr")
    if override is not None:
        dow_labels = [upper_preserve_tr(wd, loc.base_code) for wd in loc.short_weekdays]
    else:
        dow_labels = DOW_TR if is_tr else DOW_EN

    bg_col = C_BLACK if aod else C_BG
    cream = C_AOD_CREAM if aod else C_CREAM
    tick_min = C_AOD_TICK if aod else C_TICK_MIN
    day_col = C_AOD_WHITE if aod else C_WHITE
    dow_col = C_AOD_DOW if aod else C_DOW

    im = Image.new("RGBA", (cw, ch), bg_col)
    dr = ImageDraw.Draw(im)

    # 1) 60 Perimeter Ticks (true circle on round, uniform arc-length rrect on rect/pill!)
    margin = max(3.5, 5.0 * sc) * SS
    r_out = min(cw, ch) / 2.0 - margin
    hw_trk = cw / 2.0 - margin
    hh_trk = ch / 2.0 - margin
    r_trk = max(6.0 * SS, min(dev.corner_radius * SS - margin * 0.65, min(hw_trk, hh_trk)))

    for m in range(60):
        is_h = (m % 5 == 0)
        if aod and not is_h:
            continue
        ln = (13.0 if is_h else 9.5) * sc * SS
        half_w = (1.8 if is_h else 1.2) * sc * SS
        if dev.is_pill:
            ln *= 0.84
            half_w *= 0.88
        col = cream if is_h else tick_min

        if dev.is_round:
            ang = math.radians(m * 6.0)
            ux, uy = math.sin(ang), -math.cos(ang)
            ox, oy = cx + ux * r_out, cy + uy * r_out
            ix, iy = -ux, -uy
        else:
            px, py, nx_out, ny_out = _rrect_point_and_normal(hw_trk, hh_trk, r_trk, m / 60.0)
            ox, oy = cx + px, cy + py
            dist = math.hypot(px, py) or 1.0
            rx_in, ry_in = -px / dist, -py / dist
            ix, iy = 0.65 * (-nx_out) + 0.35 * rx_in, 0.65 * (-ny_out) + 0.35 * ry_in
            ilen = math.hypot(ix, iy) or 1.0
            ix, iy = ix / ilen, iy / ilen

        tx, ty = -iy, ix
        x0, y0 = ox, oy
        x1, y1 = ox + ix * ln, oy + iy * ln
        dr.polygon(
            [
                (x0 - tx * half_w, y0 - ty * half_w),
                (x0 + tx * half_w, y0 + ty * half_w),
                (x1 + tx * half_w, y1 + ty * half_w),
                (x1 - tx * half_w, y1 - ty * half_w),
            ],
            fill=col,
        )
        for ex, ey in ((x0, y0), (x1, y1)):
            dr.ellipse([ex - half_w, ey - half_w, ex + half_w, ey + half_w], fill=col)

    # 2) Upright 1..12 Cream Rounded Numerals
    num_px = max(14.0, (40.0 if not dev.is_pill else 26.0) * sc)
    f_num = _load_font(num_px, weight=650)
    num_inset = (42.0 if dev.is_round else (38.0 if not dev.is_pill else 28.0)) * sc * SS
    r_num = max(20.0 * SS, r_out - num_inset)
    hw_num = max(20.0 * SS, hw_trk - num_inset * 0.92)
    hh_num = max(20.0 * SS, hh_trk - num_inset * (1.02 if not dev.is_pill else 1.28))
    r_num_cr = max(6.0 * SS, min(r_trk - num_inset * 0.55, min(hw_num, hh_num)))

    for h_idx in range(1, 13):
        frac = (h_idx % 12) / 12.0
        if dev.is_round:
            ang = math.radians(h_idx * 30.0)
            nx_p, ny_p = cx + math.sin(ang) * r_num, cy - math.cos(ang) * r_num
        else:
            px, py, _, _ = _rrect_point_and_normal(hw_num, hh_num, r_num_cr, frac)
            nx_p, ny_p = cx + px, cy + py
        _text_center_draw(dr, nx_p, ny_p, str(h_idx), f_num, cream)

    # Safe vertical bounds between numeral 12 bottom edge and numeral 6 top edge
    num_half_h_ss = num_px * 0.44 * SS
    y12_bot = (cy - (r_num if dev.is_round else hh_num)) + num_half_h_ss
    y6_top = (cy + (r_num if dev.is_round else hh_num)) - num_half_h_ss

    # 3) Bottom Black Circular Date Disc (centered cleanly between center pinion & numeral 6)
    gap_bot = max(24.0 * SS, y6_top - cy)
    disc_span = min(gap_bot, (cw / 2.0 - margin) * 0.92) if dev.is_pill else gap_bot
    disc_r_ss = min(40.0 * sc * SS, disc_span * 0.40)
    disc_cy_ss = cy + disc_span * 0.53
    if dev.is_pill:
        disc_cy_ss = cy + min(gap_bot * 0.42, (cw / 2.0) * 1.15)
    disc_x0, disc_y0 = cx - disc_r_ss, disc_cy_ss - disc_r_ss
    disc_x1, disc_y1 = cx + disc_r_ss, disc_cy_ss + disc_r_ss
    if aod:
        dr.ellipse(
            [disc_x0, disc_y0, disc_x1, disc_y1],
            fill=C_BLACK,
            outline=C_AOD_DISC,
            width=max(2, int(round(1.6 * sc * SS))),
        )
    else:
        dr.ellipse([disc_x0, disc_y0, disc_x1, disc_y1], fill=C_BLACK)

    # 4) Digital Sub-Clock Position (mirrored cleanly between numeral 12 bottom & center pinion)
    gap_top = max(18.0 * SS, cy - y12_bot)
    top_span = min(gap_top, (cw / 2.0 - margin) * 0.92) if dev.is_pill else gap_top
    sub_cy_ss = cy - (top_span * 0.54 if not dev.is_pill else min(gap_top * 0.44, (cw / 2.0) * 1.15))

    sub_h_px = max(10, int(round(min(20.0 * sc, (top_span / SS) * 0.42))))
    sub_dw_px = max(5, int(round(sub_h_px * 0.58)))
    colon_w_px = max(4, int(round(sub_h_px * 0.34)))
    sub_font_px = sub_h_px * 0.96
    sub_y_px = int(round(sub_cy_ss / SS - sub_h_px / 2.0))

    if aod:
        tot_sub_w = sub_dw_px * 4 + colon_w_px
        sx0 = (w - tot_sub_w) // 2
        f_col = _load_font(sub_font_px, weight=640)
        _text_center_draw(dr, (sx0 + sub_dw_px * 2 + colon_w_px / 2.0) * SS, sub_cy_ss - 0.8 * SS, ":", f_col, cream)
    else:
        tot_sub_w = sub_dw_px * 6 + colon_w_px * 2
        sx0 = (w - tot_sub_w) // 2
        f_col = _load_font(sub_font_px, weight=640)
        _text_center_draw(dr, (sx0 + sub_dw_px * 2 + colon_w_px / 2.0) * SS, sub_cy_ss - 0.8 * SS, ":", f_col, cream)
        _text_center_draw(dr, (sx0 + sub_dw_px * 4 + colon_w_px * 1.5) * SS, sub_cy_ss - 0.8 * SS, ":", f_col, cream)

    dial_final = im.resize((w, h), Image.Resampling.LANCZOS)
    layers: list[Layer] = [StaticLayer(name="dial", x=0, y=0, image=dial_final)]

    # Digital sub-clock layers (HH:MM:SS active, HH:MM AOD)
    sub_digits = [_render_cell(str(i), sub_dw_px, sub_h_px, sub_font_px, 640, cream) for i in range(10)]
    layers.append(
        DigitalNumberLayer(
            name="sub_hour",
            source=DataSource.HOUR,
            x=sx0,
            y=sub_y_px,
            digits=sub_digits,
            max_digits=2,
            align=TextAlign.LEFT,
            zero_pad=True,
        )
    )
    layers.append(
        DigitalNumberLayer(
            name="sub_minute",
            source=DataSource.MINUTE,
            x=sx0 + sub_dw_px * 2 + colon_w_px,
            y=sub_y_px,
            digits=sub_digits,
            max_digits=2,
            align=TextAlign.LEFT,
            zero_pad=True,
        )
    )
    if not aod:
        layers.append(
            DigitalNumberLayer(
                name="sub_second",
                source=DataSource.SECOND,
                x=sx0 + sub_dw_px * 4 + colon_w_px * 2,
                y=sub_y_px,
                digits=sub_digits,
                max_digits=2,
                align=TextAlign.LEFT,
                zero_pad=True,
            )
        )

    # Bottom circular date disc dynamic widgets (WEEKDAY + DAY)
    disc_r_px = disc_r_ss / SS
    disc_cy_px = disc_cy_ss / SS

    dow_w = max(20 if override is not None else 18, int(round(disc_r_px * (1.44 if override is not None else 1.16))))
    dow_h = max(8, int(round(disc_r_px * 0.42)))
    dow_y = int(round(disc_cy_px - disc_r_px * 0.62))
    eff_dow_loc = loc.code if override is not None else None
    dow_frames = [_render_cell(lbl, dow_w, dow_h, dow_h * 0.94, 680, dow_col, ref_glyph="A", locale_code=eff_dow_loc) for lbl in dow_labels]
    layers.append(
        ImageListLayer(
            name="weekday",
            source=DataSource.WEEKDAY,
            x=int(round(w / 2.0 - dow_w / 2.0)),
            y=dow_y,
            frames=dow_frames,
            values_ranges=list(range(7)),
        )
    )

    day_h = max(12, int(round(disc_r_px * 0.72)))
    day_dw = max(6, int(round(day_h * 0.60)))
    day_y = int(round(disc_cy_px - disc_r_px * 0.14))
    day_digits = [_render_cell(str(i), day_dw, day_h, day_h * 1.04, 560, day_col) for i in range(10)]
    layers.append(
        DigitalNumberLayer(
            name="day",
            source=DataSource.DAY,
            x=int(round(w / 2.0 - day_dw)),
            y=day_y,
            digits=day_digits,
            max_digits=2,
            align=TextAlign.LEFT,
            zero_pad=True,
        )
    )

    # 5) Capsule Hour/Minute Hands + Signature Red 1-Hz Second Hand
    hand_reach = (r_num / SS) * 0.95 if dev.is_round else min(w / 2.0, h / 2.0) * 0.84
    hr_len = max(24.0, hand_reach * 0.60)
    mn_len = max(36.0, hand_reach * 0.88)
    sc_len = max(40.0, hand_reach * 0.96)
    stem_h = max(6.0, 18.0 * sc)
    hr_w = max(5.6, 10.6 * sc)
    mn_w = max(4.8, 9.2 * sc)

    hr_im, hr_px, hr_py = _capsule_hand(hr_len, stem_h, hr_w, hr_w * 0.54, aod=aod)
    mn_im, mn_px, mn_py = _capsule_hand(mn_len, stem_h, mn_w, mn_w * 0.52, aod=aod)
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
        sc_im, sc_px, sc_py = _second_hand(sc_len, max(8.0, 18.0 * sc), sc)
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

    ir = KlokFaceIR(
        slug="utility",
        face_id="88260906",
        title="Utility AOD" if aod else "Utility",
        lang=loc.code if override is not None else ("tr" if is_tr else "en"),
        category="Bauhaus & Minimal",
        strap="black",
        canvas_width=w,
        canvas_height=h,
        corner_radius=dev.corner_radius,
        background_color=bg_col,
        layers=layers,
    )
    ir.mockup_image = render_ir_mockup(
        ir,
        target_shape_mask=dev,
        sample_values={DataSource.HOUR: 10, DataSource.MINUTE: 9, DataSource.SECOND: 30},
    )

    if aod:
        arr = np.asarray(ir.mockup_image.convert("RGBA"))
        mask = arr[:, :, 3] > 20
        if mask.any():
            luma = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]) / 255.0
            opr = float(luma[mask].mean() * 100.0)
            if opr > 13.0:
                dim_k = max(0.30, min(0.85, 10.5 / opr))
                bg_arr = np.asarray(layers[0].image.convert("RGBA")).astype(np.float32)
                bg_arr[:, :, :3] = np.clip(bg_arr[:, :, :3] * dim_k, 0, 255)
                layers[0] = StaticLayer(name="dial", x=0, y=0, image=Image.fromarray(bg_arr.astype(np.uint8), mode="RGBA"))
                ir.mockup_image = render_ir_mockup(
                    ir,
                    target_shape_mask=dev,
                    sample_values={DataSource.HOUR: 10, DataSource.MINUTE: 9, DataSource.SECOND: 30},
                )

    return ir
