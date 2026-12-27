"""
Native 4x-Supersampled Multi-Shape Vector Adapter for `ultratr` (Ultra Digital).

- Round screens: FULL circular 60-minute progressive perimeter tick ring hugging the round
  bezel edge-to-edge + signature orange dot at 12 o'clock (zero boxy rectangle inside a circle!)
- Rect & Pill screens: uniform arc-length rounded-rectangle / pill 60-minute progressive tick
  track hugging every edge and corner evenly
- Center: giant crisp condensed HH:MM, live EN/TR weekday-day-month header, live EN/TR weather
- OLED AOD: burn-in-safe dimmed HH:MM + subtle outer guide (<10% OPR)
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from klokfaces.adapters.bauhaus_clock import _rrect_point_and_normal
from klokfaces.core.catalog import TargetDeviceProfile
from klokfaces.core.ir import (
    DataSource,
    DigitalNumberLayer,
    ImageListLayer,
    KlokFaceIR,
    Layer,
    RotationalMaskLayer,
    StaticLayer,
    TextAlign,
)
from klokfaces.core.layout import register_procedural_adapter, render_ir_mockup
from klokfaces.core.locales import get_active_locale_override, resolve_locale, upper_preserve_tr
from klokfaces.core.text_shaping import detect_script, resolve_font, shape_text

SS = 4

C_BLACK = (0, 0, 0, 255)
C_WHITE = (255, 255, 255, 255)
C_DATE = (238, 240, 244, 255)
C_LIT_H = (255, 255, 255, 255)
C_LIT_M = (232, 236, 242, 255)
C_DIM = (58, 62, 68, 255)
C_ORANGE = (255, 138, 60, 255)
C_AOD_WHITE = (146, 150, 158, 255)
C_AOD_DIM = (52, 56, 62, 255)

DOW_EN = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
MON_EN = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
WX_EN = ["CLEAR", "PARTLY CLOUDY", "CLOUDY", "STORM", "RAINY", "SNOWY", "FOGGY"]

DOW_TR = ["PAZ", "PZT", "SAL", "ÇAR", "PER", "CUM", "CMT"]
MON_TR = ["OCA", "ŞUB", "MAR", "NİS", "MAY", "HAZ", "TEM", "AĞU", "EYL", "EKİ", "KAS", "ARA"]
WX_TR = ["AÇIK", "AZ BULUTLU", "BULUTLU", "FIRTINA", "YAĞMURLU", "KARLI", "SİSLİ"]
WEATHER_CODES_7 = [0, 1, 2, 4, 8, 15, 18]


def _load_sf(px: float, weight: int = 600, width: int = 100) -> ImageFont.FreeTypeFont:
    return resolve_font("0123456789", px * SS, style="sans", weight=weight, width=width)


def _text_cell(
    text: str,
    w: int,
    h: int,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    align: str = "center",
    bg: tuple[int, int, int, int] = (0, 0, 0, 0),
    ref_text: str = "H0",
) -> Image.Image:
    im = Image.new("RGBA", (w * SS, h * SS), bg)
    dr = ImageDraw.Draw(im)
    bb = dr.textbbox((0, 0), text, font=font)
    hb = dr.textbbox((0, 0), ref_text, font=font)
    tw = bb[2] - bb[0]
    th = hb[3] - hb[1]
    if align == "left":
        tx = 1.0 * SS - bb[0]
    elif align == "right":
        tx = w * SS - 1.0 * SS - tw - bb[0]
    else:
        tx = (w * SS - tw) / 2.0 - bb[0]
    ty = (h * SS - th) / 2.0 - hb[1]
    dr.text((tx, ty), text, font=font, fill=fill)
    return im.resize((w, h), Image.Resampling.LANCZOS)


def _render_locale_cell(
    text: str,
    w: int,
    h: int,
    font_px: float,
    weight: int,
    fill: tuple[int, int, int, int],
    align: str = "center",
    locale_code: str | None = None,
    ref_text: str = "H0",
) -> Image.Image:
    cw, ch = max(2, w), max(2, h)
    im = Image.new("RGBA", (cw * SS, ch * SS), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    display = shape_text(text)
    is_nl = detect_script(display) != "latin"
    eff_px = font_px
    f = resolve_font(display, eff_px * SS, style="rounded", weight=weight, locale_code=locale_code)
    bb = dr.textbbox((0, 0), display, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    if tw > 0 and th > 0 and (tw > (cw - 2.0) * SS or th > (ch - 1.5) * SS):
        fit = min(((cw - 2.0) * SS) / tw, ((ch - 1.5) * SS) / th)
        eff_px = max(5.0, eff_px * fit)
        f = resolve_font(display, eff_px * SS, style="rounded", weight=weight, locale_code=locale_code)
        bb = dr.textbbox((0, 0), display, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
    if align == "left":
        tx = 1.0 * SS - bb[0]
    elif align == "right":
        tx = cw * SS - 1.0 * SS - tw - bb[0]
    else:
        tx = (cw * SS - tw) / 2.0 - bb[0]
    if is_nl:
        ty = (ch * SS - th) / 2.0 - bb[1]
    else:
        hb = dr.textbbox((0, 0), ref_text, font=f)
        ty = (ch * SS - (hb[3] - hb[1])) / 2.0 - hb[1]
    dr.text((tx, ty), display, font=f, fill=fill)
    return im.resize((cw, ch), Image.Resampling.LANCZOS)


def _render_tick_ring(
    w: int,
    h: int,
    shape: str,
    corner_radius: int,
    lit: bool,
    aod: bool = False,
) -> tuple[Image.Image, tuple[float, float]]:
    """Render full-bleed 60-minute perimeter tick ring (circular on round, uniform rrect on rect/pill)."""
    cw, ch = w * SS, h * SS
    cx, cy = cw / 2.0, ch / 2.0
    min_dim = min(w, h)
    sc = min_dim / 320.0

    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)

    margin = max(3.0, 4.5 * sc) * SS
    hw = cw / 2.0 - margin
    hh = ch / 2.0 - margin
    r_trk = max(4.0 * SS, min(corner_radius * SS - margin * 0.65, min(hw, hh)))
    rad_round = min(cw, ch) / 2.0 - margin

    dot_pos = (w / 2.0, margin / SS + max(4.0, 5.5 * sc))

    for m in range(1, 60):
        is_h = (m % 5 == 0)
        if aod:
            if not is_h:
                continue
            col = C_AOD_DIM
        else:
            col = (C_LIT_H if is_h else C_LIT_M) if lit else C_DIM

        ln = (12.0 if is_h else 8.5) * sc * SS
        half_w = (1.65 if is_h else 1.1) * sc * SS
        if shape == "pill":
            ln *= 0.85
            half_w *= 0.88

        if shape == "round":
            a = math.radians(m * 6.0)
            ux, uy = math.sin(a), -math.cos(a)
            ox, oy = cx + ux * rad_round, cy + uy * rad_round
            ix, iy = -ux, -uy
        else:
            # Uniform arc-length along rounded-rect / pill perimeter
            px, py, nx_out, ny_out = _rrect_point_and_normal(hw, hh, r_trk, m / 60.0)
            ox, oy = cx + px, cy + py
            # Blend inward curve normal with radial-to-center for horological alignment
            dist = math.hypot(px, py) or 1.0
            rx_in, ry_in = -px / dist, -py / dist
            ix, iy = 0.68 * (-nx_out) + 0.32 * rx_in, 0.68 * (-ny_out) + 0.32 * ry_in
            ilen = math.hypot(ix, iy) or 1.0
            ix, iy = ix / ilen, iy / ilen

        tx, ty = -iy, ix
        x0, y0 = ox, oy
        x1, y1 = ox + ix * ln, oy + iy * ln
        poly = [
            (x0 - tx * half_w, y0 - ty * half_w),
            (x0 + tx * half_w, y0 + ty * half_w),
            (x1 + tx * half_w, y1 + ty * half_w),
            (x1 - tx * half_w, y1 - ty * half_w),
        ]
        dr.polygon(poly, fill=col)

    return im.resize((w, h), Image.Resampling.LANCZOS), dot_pos


@register_procedural_adapter("ultratr")
def build_ultra_digital_native(dev: TargetDeviceProfile, lang: str = "en", aod: bool = False) -> KlokFaceIR:
    w, h = dev.width, dev.height
    min_dim = min(w, h)
    sc = min_dim / 320.0
    override = get_active_locale_override()
    loc = resolve_locale(lang)
    is_tr = (loc.base_code == "tr") if override is not None else (lang == "tr")
    if override is not None:
        dow_lbls = [upper_preserve_tr(wd, loc.base_code) for wd in loc.short_weekdays]
        mon_lbls = [upper_preserve_tr(m, loc.base_code) for m in loc.short_months]
        wx_lbls = [upper_preserve_tr(x, loc.base_code) for x in loc.weather_labels]
    else:
        dow_lbls = DOW_TR if is_tr else DOW_EN
        mon_lbls = MON_TR if is_tr else MON_EN
        wx_lbls = WX_TR if is_tr else WX_EN

    layers: list[Layer] = [StaticLayer(name="dial", x=0, y=0, image=Image.new("RGBA", (w, h), C_BLACK))]

    if aod:
        aod_ring, dot_pos = _render_tick_ring(w, h, dev.shape, dev.corner_radius, lit=False, aod=True)
        layers.append(StaticLayer(name="aod_ticks", x=0, y=0, image=aod_ring))
    else:
        lit_ring, dot_pos = _render_tick_ring(w, h, dev.shape, dev.corner_radius, lit=True, aod=False)
        dim_ring, _ = _render_tick_ring(w, h, dev.shape, dev.corner_radius, lit=False, aod=False)
        layers.append(
            RotationalMaskLayer(
                name="minute_ring",
                source=DataSource.MINUTE,
                x=0,
                y=0,
                foreground=lit_ring,
                background=dim_ring,
                pivot_x=w // 2,
                pivot_y=h // 2,
                max_value=60,
                max_degrees=3600,
            )
        )

    # Signature orange dot at 12 o'clock
    dot_sz = max(8, int(round(12 * sc)))
    dot_im = Image.new("RGBA", (dot_sz * SS, dot_sz * SS), (0, 0, 0, 0))
    dr_dot = ImageDraw.Draw(dot_im)
    r_dot = dot_sz * 0.36 * SS
    c_dot = dot_sz * SS / 2.0
    dot_col = (140, 74, 34, 255) if aod else C_ORANGE
    dr_dot.ellipse([c_dot - r_dot, c_dot - r_dot, c_dot + r_dot, c_dot + r_dot], fill=dot_col)
    dot_im = dot_im.resize((dot_sz, dot_sz), Image.Resampling.LANCZOS)
    layers.append(
        StaticLayer(
            name="dot_12",
            x=int(round(dot_pos[0] - dot_sz / 2.0)),
            y=max(2, int(round(dot_pos[1] - dot_sz / 2.0))),
            image=dot_im,
        )
    )

    # Inner safe geometry
    if dev.is_round:
        safe_w = w * 0.72
        safe_h = h * 0.72
    elif dev.is_pill:
        safe_w = w * 0.78
        safe_h = h * 0.58
    else:
        safe_w = w * 0.80
        safe_h = h * 0.78

    # Huge compressed HH:MM centered vertically
    time_h = max(44, int(round(min(safe_h * 0.56, safe_w * 0.68))))
    colon_w = max(8, int(round(time_h * 0.10)))
    digit_w = max(14, int(round((safe_w - colon_w - 6) / 4.0)))
    time_h = max(36, int(round(min(time_h, digit_w * 3.0))))
    time_y = (h - time_h) // 2 + int(round(2 * sc))

    f_time = _load_sf(time_h * 1.18, weight=420, width=30)
    t_col = C_AOD_WHITE if aod else C_WHITE
    t_digits = [_text_cell(str(i), digit_w, time_h, f_time, t_col, ref_text="0") for i in range(10)]

    total_t_w = digit_w * 4 + colon_w
    tx0 = (w - total_t_w) // 2

    layers.append(
        DigitalNumberLayer(
            name="hour",
            source=DataSource.HOUR,
            x=tx0,
            y=time_y,
            digits=t_digits,
            max_digits=2,
            align=TextAlign.LEFT,
            zero_pad=True,
        )
    )
    colon_im = _text_cell(":", colon_w, time_h, f_time, t_col, ref_text="0")
    layers.append(StaticLayer(name="colon", x=tx0 + digit_w * 2, y=time_y, image=colon_im))
    layers.append(
        DigitalNumberLayer(
            name="minute",
            source=DataSource.MINUTE,
            x=tx0 + digit_w * 2 + colon_w,
            y=time_y,
            digits=t_digits,
            max_digits=2,
            align=TextAlign.LEFT,
            zero_pad=True,
        )
    )

    # Top Date Line ("FRI 18 DEC" / "CUM 18 ARA")
    date_h = max(14, int(round(min(24 * sc, (time_y - dot_pos[1]) * 0.52))))
    date_y = max(int(round(dot_pos[1] + dot_sz * 0.65)), time_y - date_h - max(6, int(round(10 * sc))))
    f_date = _load_sf(date_h * 0.90, weight=620, width=100)
    d_col = C_AOD_WHITE if aod else C_DATE

    day_dw = max(8, int(round(date_h * 0.62)))
    gap = max(3, int(round(date_h * 0.28)))
    if override is not None:
        dow_factor = 3.2 if any(len(s) > 4 for s in dow_lbls) else 2.2
        mon_factor = 3.2 if any(len(s) > 4 for s in mon_lbls) else 2.2
        max_side = max(24, int(round((safe_w - day_dw * 2 - gap * 2) * 0.48)))
        dow_w = min(max_side, max(24, int(round(date_h * dow_factor))))
        mon_w = min(max_side, max(24, int(round(date_h * mon_factor))))
    else:
        dow_w = max(24, int(round(date_h * 2.0)))
        mon_w = max(24, int(round(date_h * 2.05)))
    date_tot = dow_w + gap + day_dw * 2 + gap + mon_w
    dx0 = (w - date_tot) // 2

    if override is not None:
        dow_frames = [_render_locale_cell(lbl, dow_w, date_h, date_h * 0.90, 650, d_col, align="right", locale_code=loc.code) for lbl in dow_lbls]
        mon_frames = [_render_locale_cell(lbl, mon_w, date_h, date_h * 0.90, 650, d_col, align="left", locale_code=loc.code) for lbl in mon_lbls]
    else:
        dow_frames = [_text_cell(lbl, dow_w, date_h, f_date, d_col, align="right") for lbl in dow_lbls]
        mon_frames = [_text_cell(lbl, mon_w, date_h, f_date, d_col, align="left") for lbl in mon_lbls]
    day_digits = [_text_cell(str(i), day_dw, date_h, f_date, d_col) for i in range(10)]

    layers.append(
        ImageListLayer(
            name="weekday",
            source=DataSource.WEEKDAY,
            x=dx0,
            y=date_y,
            frames=dow_frames,
            values_ranges=list(range(7)),
        )
    )
    layers.append(
        DigitalNumberLayer(
            name="day",
            source=DataSource.DAY,
            x=dx0 + dow_w + gap,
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
            x=dx0 + dow_w + gap + day_dw * 2 + gap,
            y=date_y,
            frames=mon_frames,
            values_ranges=list(range(1, 13)),
        )
    )

    # Bottom Live Weather text (omitted in AOD for ultra-clean burn-in-safe look)
    if not aod:
        wx_h = max(14, int(round(date_h * 0.96)))
        wx_w = max(80, int(round(safe_w * 0.92)))
        wx_y = min(h - int(round(22 * sc)) - wx_h, time_y + time_h + max(6, int(round(12 * sc))))
        if override is not None:
            wx_frames = [_render_locale_cell(lbl, wx_w, wx_h, wx_h * 0.88, 660, C_WHITE, align="center", locale_code=loc.code) for lbl in wx_lbls]
        else:
            f_wx = _load_sf(wx_h * 0.84, weight=620, width=90 if dev.is_pill else 100)
            wx_frames = [_text_cell(lbl, wx_w, wx_h, f_wx, C_WHITE) for lbl in wx_lbls]
        layers.append(
            ImageListLayer(
                name="weather_text",
                source=DataSource.WEATHER_TYPE,
                x=(w - wx_w) // 2,
                y=wx_y,
                frames=wx_frames,
                values_ranges=list(WEATHER_CODES_7),
            )
        )

    ir = KlokFaceIR(
        slug="ultratr",
        face_id="88260907",
        title="Ultra Digital AOD" if aod else "Ultra Digital",
        lang=loc.code if override is not None else ("tr" if is_tr else "en"),
        category="Digital & Calendar",
        strap="black",
        canvas_width=w,
        canvas_height=h,
        corner_radius=dev.corner_radius,
        background_color=C_BLACK,
        layers=layers,
    )
    ir.mockup_image = render_ir_mockup(
        ir,
        target_shape_mask=dev,
        sample_values={DataSource.HOUR: 10, DataSource.MINUTE: 39, DataSource.SECOND: 25},
    )
    return ir
