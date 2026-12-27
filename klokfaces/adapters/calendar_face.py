"""
Monochrome Dark Calendar Studio Renderer — Exact 14 Single-Color Editions
matching every Bauhaus Night Lume Super-LumiNova hue on pure OLED `#000000`.

Every single element (`HH:MM`, month header, weekday columns, upcoming & weekend days,
past days, today pill with inverted `#000000` numeral, hairline divider, and year) is
strictly rendered in tonal shades of ONE single color — ZERO white+blue mixing!

EXACT 14 MONOCHROME CALENDAR EDITIONS:
  01. calendar_red       — #DF0E0F Tactical Night-Vision Red
  02. calendar_orange    — #FF950E Vivid Amber-Orange
  03. calendar_lavender  — #B6AFFF Soft Periwinkle Lavender
  04. calendar_pink      — #FFA5C4 Pastel Rose Pink
  05. calendar_seafoam   — #95D8C3 Seafoam Mint
  06. calendar_sky       — #7CE5FF Bright Sky Blue
  07. calendar_cyan      — #0CF4FF Electric Cyan
  08. calendar_amber     — #FFD9A8 Warm Radium Cream-Amber
  09. calendar_green     — #2AFF27 Classic Neon C3 Green
  10. calendar_aqua      — #0BFFD1 Vivid Turquoise Aqua
  11. calendar_yellow    — #FFEC52 Electric Yellow
  12. calendar_lime      — #A1FFB5 Pastel Mint-Lime
  13. calendar_ice       — #7EFFFF Glacial Ice Cyan
  14. calendar_white     — #FFFFFF Crisp Pure White
"""

from __future__ import annotations

import calendar
import datetime
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from klokfaces.core.catalog import TargetDeviceProfile
from klokfaces.core.ir import (
    DataSource,
    DigitalNumberLayer,
    ImageListLayer,
    KlokFaceIR,
    Layer,
    StaticLayer,
    TextAlign,
)
from klokfaces.core.layout import PROCEDURAL_ADAPTERS, render_ir_mockup
from klokfaces.core.locales import resolve_locale
from klokfaces.core.text_shaping import detect_script, resolve_font, shape_text

SS = 4

MONTHS_TR = [
    "", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
    "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
]
WEEKDAYS_TR = ["Pt", "Sa", "Ça", "Pe", "Cu", "Ct", "Pz"]

MONTHS_EN = [
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
WEEKDAYS_EN = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]

C_BLACK = (0, 0, 0, 255)


def _shade(rgb: tuple[int, int, int], k: float) -> tuple[int, int, int, int]:
    return (
        max(0, min(255, int(round(rgb[0] * k)))),
        max(0, min(255, int(round(rgb[1] * k)))),
        max(0, min(255, int(round(rgb[2] * k)))),
        255,
    )


@dataclass(frozen=True)
class CalendarTheme:
    slug: str
    title: str
    preview_name: str
    wf_id: str
    glow: tuple[int, int, int]
    summary_tr: str
    summary_en: str


CALENDAR_THEMES: tuple[CalendarTheme, ...] = (
    CalendarTheme(
        "calendar_red", "Calendar Red", "Calendar_Red", "88260951", (223, 14, 15),
        "Saf siyah OLED zemin üzerinde yalnızca gece görüş kırmızısı (#DF0E0F) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in night-vision red (#DF0E0F) shades.",
    ),
    CalendarTheme(
        "calendar_orange", "Calendar Orange", "Calendar_Orange", "88260952", (255, 149, 14),
        "Saf siyah OLED zemin üzerinde yalnızca parlak turuncu (#FF950E) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in amber-orange (#FF950E) shades.",
    ),
    CalendarTheme(
        "calendar_lavender", "Calendar Lavender", "Calendar_Lavender", "88260953", (182, 175, 255),
        "Saf siyah OLED zemin üzerinde yalnızca lavanta moru (#B6AFFF) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in periwinkle-lavender (#B6AFFF) shades.",
    ),
    CalendarTheme(
        "calendar_pink", "Calendar Pink", "Calendar_Pink", "88260954", (255, 165, 196),
        "Saf siyah OLED zemin üzerinde yalnızca pastel gül pembesi (#FFA5C4) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in pastel rose-pink (#FFA5C4) shades.",
    ),
    CalendarTheme(
        "calendar_seafoam", "Calendar Seafoam", "Calendar_Seafoam", "88260955", (149, 216, 195),
        "Saf siyah OLED zemin üzerinde yalnızca deniz köpüğü nane (#95D8C3) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in seafoam-mint (#95D8C3) shades.",
    ),
    CalendarTheme(
        "calendar_sky", "Calendar Sky", "Calendar_Sky", "88260956", (124, 229, 255),
        "Saf siyah OLED zemin üzerinde yalnızca gök mavisi (#7CE5FF) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in bright sky-blue (#7CE5FF) shades.",
    ),
    CalendarTheme(
        "calendar_cyan", "Calendar Cyan", "Calendar_Cyan", "88260957", (12, 244, 255),
        "Saf siyah OLED zemin üzerinde yalnızca elektrik camgöbeği (#0CF4FF) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in electric cyan (#0CF4FF) shades.",
    ),
    CalendarTheme(
        "calendar_amber", "Calendar Amber", "Calendar_Amber", "88260958", (255, 217, 168),
        "Saf siyah OLED zemin üzerinde yalnızca sıcak radyum-amber (#FFD9A8) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in radium cream-amber (#FFD9A8) shades.",
    ),
    CalendarTheme(
        "calendar_green", "Calendar Green", "Calendar_Green", "88260959", (42, 255, 39),
        "Saf siyah OLED zemin üzerinde yalnızca klasik neon C3 yeşil (#2AFF27) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in neon C3 green (#2AFF27) shades.",
    ),
    CalendarTheme(
        "calendar_aqua", "Calendar Aqua", "Calendar_Aqua", "88260960", (11, 255, 209),
        "Saf siyah OLED zemin üzerinde yalnızca canlı turkuaz (#0BFFD1) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in turquoise-aqua (#0BFFD1) shades.",
    ),
    CalendarTheme(
        "calendar_yellow", "Calendar Yellow", "Calendar_Yellow", "88260961", (255, 236, 82),
        "Saf siyah OLED zemin üzerinde yalnızca elektrik sarısı (#FFEC52) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in electric yellow (#FFEC52) shades.",
    ),
    CalendarTheme(
        "calendar_lime", "Calendar Lime", "Calendar_Lime", "88260962", (161, 255, 181),
        "Saf siyah OLED zemin üzerinde yalnızca pastel limon-nane (#A1FFB5) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in pastel mint-lime (#A1FFB5) shades.",
    ),
    CalendarTheme(
        "calendar_ice", "Calendar Ice", "Calendar_Ice", "88260963", (126, 255, 255),
        "Saf siyah OLED zemin üzerinde yalnızca buzul camgöbeği (#7EFFFF) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in glacial ice-cyan (#7EFFFF) shades.",
    ),
    CalendarTheme(
        "calendar_white", "Calendar White", "Calendar_White", "88260964", (255, 255, 255),
        "Saf siyah OLED zemin üzerinde yalnızca saf beyaz (#FFFFFF) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in pure white (#FFFFFF) shades.",
    ),
)

CALENDAR_THEME_BY_SLUG: dict[str, CalendarTheme] = {t.slug: t for t in CALENDAR_THEMES}


def _sf_font(
    size_px: float,
    weight: int = 680,
    text: str = "",
    locale_code: str | None = None,
) -> ImageFont.FreeTypeFont:
    return resolve_font(text, size_px * SS, style="rounded", weight=weight, locale_code=locale_code)


def _text_cell(
    text: str,
    cell: tuple[int, int],
    font_px: float,
    color: tuple[int, int, int, int],
    weight: int = 720,
    align: str = "center",
    ref_glyph: str = "0H",
    locale_code: str | None = None,
) -> Image.Image:
    w, h = max(2, int(cell[0])), max(2, int(cell[1]))
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    display = shape_text(text)
    is_non_lat = detect_script(display) != "latin"
    f = _sf_font(font_px, weight=weight, text=display, locale_code=locale_code)
    bb = dr.textbbox((0, 0), display, font=f)
    tw = bb[2] - bb[0]
    if tw > (w - 2.5) * SS and tw > 0:
        font_px = max(5.0, font_px * ((w - 3.0) * SS) / tw)
        f = _sf_font(font_px, weight=weight, text=display, locale_code=locale_code)
        bb = dr.textbbox((0, 0), display, font=f)
        tw = bb[2] - bb[0]
    if is_non_lat:
        th = bb[3] - bb[1]
        ty = (h * SS - th) / 2.0 - bb[1]
    else:
        hb = dr.textbbox((0, 0), ref_glyph, font=f)
        th = hb[3] - hb[1]
        ty = (h * SS - th) / 2.0 - hb[1]
    if align == "left":
        tx = 1.5 * SS - bb[0]
    elif align == "right":
        tx = w * SS - 1.5 * SS - tw - bb[0]
    else:
        tx = (w * SS - tw) / 2.0 - bb[0]
    dr.text((tx, ty), display, font=f, fill=color)
    return im.resize((w, h), Image.Resampling.LANCZOS)


def _render_day_pill(
    day_num: int,
    state: str,
    is_weekend: bool,
    cell_w: int,
    cell_h: int,
    font_px: float,
    c_pill: tuple[int, int, int, int],
    c_future: tuple[int, int, int, int],
    c_wk_end: tuple[int, int, int, int],
    c_past: tuple[int, int, int, int],
) -> Image.Image:
    w, h = max(6, int(cell_w)), max(6, int(cell_h))
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)

    if state == "today":
        pad_s = max(1.0, 1.2 * (h / 32.0)) * SS
        rad = min(w * SS - 2 * pad_s, h * SS - 2 * pad_s) / 2.0
        dr.rounded_rectangle(
            [pad_s, pad_s, w * SS - pad_s, h * SS - pad_s],
            radius=rad,
            fill=c_pill,
        )
        fg = C_BLACK  # Pure black cutout numeral for crisp monochrome legibility
        weight = 780
    elif state == "past":
        fg = c_past
        weight = 620
    else:
        fg = c_wk_end if is_weekend else c_future
        weight = 700

    f = _sf_font(font_px, weight=weight)
    txt = str(day_num)
    bb = dr.textbbox((0, 0), txt, font=f)
    hb = dr.textbbox((0, 0), "0", font=f)
    tx = (w * SS - (bb[2] - bb[0])) / 2.0 - bb[0]
    ty = (h * SS - (hb[3] - hb[1])) / 2.0 - hb[1]
    dr.text((tx, ty), txt, font=f, fill=fg)
    return im.resize((w, h), Image.Resampling.LANCZOS)


def build_monochrome_calendar(
    theme: CalendarTheme,
    dev: TargetDeviceProfile,
    lang: str = "en",
    aod: bool = False,
) -> KlokFaceIR:
    loc = resolve_locale(lang)
    year, month = loc.year, loc.month
    days_in_month = calendar.monthrange(year, month)[1]
    weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(year, month)
    n_rows = len(weeks)

    month_label = loc.calendar_month_label
    weekdays = loc.calendar_weekdays

    g = theme.glow
    if aod:
        c_time = _shade(g, 0.58)
        c_hdr = _shade(g, 0.50)
        c_pill = _shade(g, 0.46)
        c_future = _shade(g, 0.40)
        c_wk_fg = _shade(g, 0.34)
        c_wk_end = _shade(g, 0.24)
        c_past = _shade(g, 0.16)
        c_div = _shade(g, 0.14)
        c_year = _shade(g, 0.16)
    else:
        c_time = _shade(g, 1.00)
        c_hdr = _shade(g, 1.00)
        c_pill = _shade(g, 1.00)
        c_future = _shade(g, 0.86)
        c_wk_fg = _shade(g, 0.72)
        c_wk_end = _shade(g, 0.50)
        c_past = _shade(g, 0.28)
        c_div = _shade(g, 0.24)
        c_year = _shade(g, 0.28)

    w, h = dev.width, dev.height
    cx, cy = w / 2.0, h / 2.0
    D = min(w, h)
    R = D / 2.0

    bg_im = Image.new("RGBA", (w * SS, h * SS), C_BLACK)
    dr = ImageDraw.Draw(bg_im)

    if dev.is_round:
        pad = max(7.0, D * 0.028)
        r_safe = R - pad

        def chord_hw(yy: float) -> float:
            dy = abs(yy - cy)
            return math.sqrt(max(0.0, r_safe * r_safe - dy * dy))

        # Top dome: bold centered HH:MM + single-color month name
        y_time = int(round(D * 0.055))
        t_h = max(14, int(round(D * 0.112)))
        t_dw = max(8, int(round(t_h * 0.62)))
        colon_w = max(4, int(round(t_h * 0.28)))
        t_font_px = t_h * 0.96
        time_tot_w = t_dw * 4 + colon_w
        hx = (w - time_tot_w) // 2
        mx = hx + t_dw * 2 + colon_w

        y_mon = y_time + t_h + max(2, int(round(D * 0.008)))
        mon_h = max(12, int(round(D * 0.068)))
        mon_w = max(60, int(round(min(2.0 * chord_hw(y_mon + mon_h * 0.5) - 6.0, D * 0.64))))
        mon_px = mon_h * (0.94 if len(month_label) <= 7 else (0.84 if len(month_label) <= 9 else 0.70))
        mon_im = _text_cell(month_label, (mon_w, mon_h), mon_px, c_hdr, weight=740, align="center", ref_glyph="Ag", locale_code=loc.code)
        bg_im.alpha_composite(
            mon_im.resize((mon_w * SS, mon_h * SS), Image.Resampling.LANCZOS),
            ((w - mon_w) // 2 * SS, y_mon * SS),
        )

        # Wide equatorial 7-column calendar grid chord-fitted across the circular face!
        y_wk = y_mon + mon_h + max(2, int(round(D * 0.012)))
        wk_h = max(10, int(round(D * 0.046)))
        y_grid_top = y_wk + wk_h + max(4, int(round(D * 0.016)))
        y_grid_bot = int(round(D * 0.805))
        row_pitch = (y_grid_bot - y_grid_top) / float(n_rows)

        max_hw = min(R * 0.90, chord_hw(y_wk + wk_h * 0.45))
        for r_idx, week in enumerate(weeks):
            ry_top = y_grid_top + r_idx * row_pitch + row_pitch * 0.09
            ry_bot = y_grid_top + r_idx * row_pitch + row_pitch * 0.91
            for c_idx, day_num in enumerate(week):
                if day_num == 0:
                    continue
                edge_units = abs(c_idx - 3.0) + 0.50
                for ry in (ry_top, ry_bot):
                    dy = abs(ry - cy)
                    if dy < r_safe:
                        avail_hw = math.sqrt(r_safe * r_safe - dy * dy)
                        max_hw = min(max_hw, avail_hw * (3.5 / edge_units))
        grid_w = max(84.0, 2.0 * max_hw)
        col_pitch = grid_w / 7.0
        gx0 = cx - grid_w / 2.0

        cell_w = max(8, int(round(col_pitch - max(1.0, D * 0.004))))
        cell_h = max(8, int(round(min(row_pitch * 0.84, col_pitch * 0.82))))
        day_font_px = max(8.5, min(cell_h * 0.78, cell_w * 0.58))
        wk_font_px = max(7.5, min(wk_h * 0.88, col_pitch * 0.46))

        # Bottom dome year label
        yr_h = max(9, int(round(D * 0.048)))
        yr_y = int(round(D * 0.842))
        yr_im = _text_cell(str(year), (max(34, int(round(D * 0.22))), yr_h), yr_h * 0.92, c_year, weight=640)
        bg_im.alpha_composite(
            yr_im.resize((yr_im.width * SS, yr_im.height * SS), Image.Resampling.LANCZOS),
            ((w - yr_im.width) // 2 * SS, yr_y * SS),
        )
    elif dev.is_pill:
        pad_x = max(4.0, w * 0.03)
        grid_w = w - 2.0 * pad_x
        col_pitch = grid_w / 7.0
        gx0 = pad_x

        y_time = int(round(h * 0.14))
        t_h = max(18, int(round(w * 0.22)))
        t_dw = max(10, int(round(t_h * 0.62)))
        colon_w = max(5, int(round(t_h * 0.26)))
        t_font_px = t_h * 0.96
        time_tot_w = t_dw * 4 + colon_w
        hx = (w - time_tot_w) // 2
        mx = hx + t_dw * 2 + colon_w

        y_mon = y_time + t_h + 6
        mon_h = max(14, int(round(w * 0.14)))
        mon_w = int(round(grid_w))
        mon_im = _text_cell(month_label, (mon_w, mon_h), mon_h * 0.88, c_hdr, weight=740, align="center", ref_glyph="Ag", locale_code=loc.code)
        bg_im.alpha_composite(
            mon_im.resize((mon_w * SS, mon_h * SS), Image.Resampling.LANCZOS),
            (int(round(gx0)) * SS, y_mon * SS),
        )

        y_wk = y_mon + mon_h + 10
        wk_h = max(12, int(round(col_pitch * 0.66)))
        y_grid_top = y_wk + wk_h + 6
        row_pitch = max(22.0, min(col_pitch * 1.18, (h * 0.78 - y_grid_top) / float(n_rows)))

        cell_w = max(12, int(round(col_pitch - 1.5)))
        cell_h = max(14, int(round(row_pitch * 0.80)))
        day_font_px = max(9.0, min(cell_h * 0.66, cell_w * 0.54))
        wk_font_px = max(7.5, min(wk_h * 0.82, col_pitch * 0.44))

        yr_h = max(12, int(round(w * 0.085)))
        yr_y = int(round(y_grid_top + n_rows * row_pitch + 10))
        yr_im = _text_cell(str(year), (int(round(grid_w)), yr_h), yr_h * 0.86, c_year, weight=640)
        bg_im.alpha_composite(
            yr_im.resize((yr_im.width * SS, yr_im.height * SS), Image.Resampling.LANCZOS),
            (int(round(gx0)) * SS, yr_y * SS),
        )
    else:
        # Rect / square display: corner-safe monochrome header + full-width 7-col grid
        pad_x = max(5.0, w * 0.032)
        top_pad_x = max(pad_x, dev.corner_radius * 0.42)
        grid_w = w - 2.0 * pad_x
        col_pitch = grid_w / 7.0
        gx0 = pad_x

        y_top = max(8, int(round(max(h * 0.040, dev.corner_radius * 0.14))))
        t_h = max(14, int(round(h * 0.086)))
        t_dw = max(8, int(round(min(t_h * 0.62, w * 0.054))))
        colon_w = max(4, int(round(t_dw * 0.44)))
        t_font_px = max(10.0, min(t_h * 0.96, t_dw * 1.52))
        time_tot_w = t_dw * 4 + colon_w
        y_time = y_top + 2
        hx = int(round(w - top_pad_x - time_tot_w))
        mx = hx + t_dw * 2 + colon_w

        mon_h = max(14, int(round(t_h * 1.06)))
        mon_w = max(40, int(round(hx - top_pad_x - 6)))
        mon_px = max(10.0, min(mon_h * 0.90, mon_w * (0.24 if len(month_label) <= 7 else (0.19 if len(month_label) <= 9 else 0.16))))
        mon_im = _text_cell(month_label, (mon_w, mon_h), mon_px, c_hdr, weight=740, align="left", ref_glyph="Ag", locale_code=loc.code)
        bg_im.alpha_composite(
            mon_im.resize((mon_w * SS, mon_h * SS), Image.Resampling.LANCZOS),
            (int(round(top_pad_x)) * SS, y_top * SS),
        )

        y_wk = y_top + mon_h + max(4, int(round(h * 0.025)))
        wk_h = max(10, int(round(h * 0.064)))
        y_grid_top = y_wk + wk_h + max(5, int(round(h * 0.032)))
        y_grid_bot = int(round(h * 0.905))
        row_pitch = (y_grid_bot - y_grid_top) / float(n_rows)

        cell_w = max(8, int(round(col_pitch - max(1.0, w * 0.008))))
        cell_h = max(8, int(round(min(row_pitch * 0.78, col_pitch * 0.80))))
        day_font_px = max(7.5, min(cell_h * 0.74, cell_w * 0.54))
        wk_font_px = max(6.5, min(wk_h * 0.76, col_pitch * 0.42))

        yr_h = max(9, int(round(h * 0.048)))
        yr_w = max(28, int(round(col_pitch * 1.75)))
        yr_y = int(round(h * 0.922))
        yr_im = _text_cell(str(year), (yr_w, yr_h), yr_h * 0.88, c_year, weight=640, align="center")
        bg_im.alpha_composite(
            yr_im.resize((yr_w * SS, yr_h * SS), Image.Resampling.LANCZOS),
            (int(round(gx0 + 5.25 * col_pitch - yr_w / 2.0)) * SS, yr_y * SS),
        )

    # Weekday headers & hairline divider directly on background
    for col, lbl in enumerate(weekdays):
        fg = c_wk_end if col >= 5 else c_wk_fg
        cx_col = (gx0 + (col + 0.5) * col_pitch) * SS
        cy_wk = (y_wk + wk_h * 0.42) * SS
        disp = shape_text(lbl)
        is_nl = detect_script(disp) != "latin"
        eff_px = wk_font_px
        f_wk = _sf_font(eff_px, weight=700, text=disp, locale_code=loc.code)
        bb = dr.textbbox((0, 0), disp, font=f_wk)
        max_col_w = col_pitch * 0.88 * SS
        if bb[2] - bb[0] > max_col_w and bb[2] > bb[0]:
            eff_px = max(5.0, eff_px * max_col_w / (bb[2] - bb[0]))
            f_wk = _sf_font(eff_px, weight=700, text=disp, locale_code=loc.code)
            bb = dr.textbbox((0, 0), disp, font=f_wk)
        if is_nl:
            ty_wk = cy_wk - (bb[3] - bb[1]) / 2.0 - bb[1]
        else:
            hb = dr.textbbox((0, 0), "Pt", font=f_wk)
            ty_wk = cy_wk - (hb[3] - hb[1]) / 2.0 - hb[1]
        dr.text((cx_col - (bb[2] - bb[0]) / 2.0 - bb[0], ty_wk), disp, font=f_wk, fill=fg)

    div_y = int(round((y_wk + wk_h) * SS))
    div_h = max(2, int(round(1.2 * (D / 320.0) * SS)))
    dr.rectangle([int(round((gx0 + 2.0) * SS)), div_y, int(round((gx0 + grid_w - 2.0) * SS)), div_y + div_h], fill=c_div)

    dial_final = bg_im.resize((w, h), Image.Resampling.LANCZOS)
    layers: list[Layer] = [StaticLayer(name="dial", x=0, y=0, image=dial_final)]

    # Live digital HH:MM + crisp circular colon (strictly monochrome!)
    t_digits = [_text_cell(str(i), (t_dw, t_h), t_font_px, c_time, weight=740, ref_glyph="0") for i in range(10)]
    layers.append(
        DigitalNumberLayer(
            name="hour", source=DataSource.HOUR, x=hx, y=y_time, digits=t_digits, max_digits=2, align=TextAlign.LEFT, zero_pad=True
        )
    )
    layers.append(
        DigitalNumberLayer(
            name="minute", source=DataSource.MINUTE, x=mx, y=y_time, digits=t_digits, max_digits=2, align=TextAlign.LEFT, zero_pad=True
        )
    )
    col_im = Image.new("RGBA", (colon_w * SS, t_h * SS), (0, 0, 0, 0))
    cdr = ImageDraw.Draw(col_im)
    rd = max(1.6, min(colon_w, t_h) * 0.22) * SS
    ccx = colon_w * SS / 2.0
    for fy in (0.33, 0.67):
        cdr.ellipse([ccx - rd, t_h * SS * fy - rd, ccx + rd, t_h * SS * fy + rd], fill=c_time)
    layers.append(
        StaticLayer(name="colon", x=hx + t_dw * 2, y=y_time, image=col_im.resize((colon_w, t_h), Image.Resampling.LANCZOS))
    )

    # Dynamic single-color calendar day pills (auto-advancing at midnight via DataSource.DAY!)
    for r_idx, week in enumerate(weeks):
        ry_c = y_grid_top + (r_idx + 0.5) * row_pitch
        for c_idx, day_num in enumerate(week):
            if day_num == 0:
                continue
            is_wkend = c_idx >= 5
            cx_c = gx0 + (c_idx + 0.5) * col_pitch
            px_day = int(round(cx_c - cell_w / 2.0))
            py_day = int(round(ry_c - cell_h / 2.0))

            if day_num == 1:
                frames = [
                    _render_day_pill(day_num, "today", is_wkend, cell_w, cell_h, day_font_px, c_pill, c_future, c_wk_end, c_past),
                    _render_day_pill(day_num, "past", is_wkend, cell_w, cell_h, day_font_px, c_pill, c_future, c_wk_end, c_past),
                ]
                vr = [1, 31]
            elif day_num == days_in_month:
                frames = [
                    _render_day_pill(day_num, "future", is_wkend, cell_w, cell_h, day_font_px, c_pill, c_future, c_wk_end, c_past),
                    _render_day_pill(day_num, "today", is_wkend, cell_w, cell_h, day_font_px, c_pill, c_future, c_wk_end, c_past),
                ]
                vr = [day_num - 1, 31]
            else:
                frames = [
                    _render_day_pill(day_num, "future", is_wkend, cell_w, cell_h, day_font_px, c_pill, c_future, c_wk_end, c_past),
                    _render_day_pill(day_num, "today", is_wkend, cell_w, cell_h, day_font_px, c_pill, c_future, c_wk_end, c_past),
                    _render_day_pill(day_num, "past", is_wkend, cell_w, cell_h, day_font_px, c_pill, c_future, c_wk_end, c_past),
                ]
                vr = [day_num - 1, day_num, 31]

            layers.append(
                ImageListLayer(
                    name=f"day_{day_num:02d}",
                    source=DataSource.DAY,
                    x=px_day,
                    y=py_day,
                    frames=frames,
                    values_ranges=vr,
                )
            )

    ir = KlokFaceIR(
        slug=theme.slug,
        face_id=theme.wf_id,
        title=f"{theme.title} AOD" if aod else theme.title,
        lang=loc.code,
        category="Monochrome Calendar",
        strap="black",
        canvas_width=w,
        canvas_height=h,
        corner_radius=dev.corner_radius,
        background_color=C_BLACK,
        layers=layers,
    )
    ir.mockup_image = render_ir_mockup(ir, target_shape_mask=dev)

    if aod:
        arr = np.asarray(ir.mockup_image.convert("RGBA"))
        m = arr[:, :, 3] > 20
        if m.any():
            luma = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]) / 255.0
            opr = float(luma[m].mean() * 100.0)
            if opr > 9.5:
                dim_k = max(0.35, min(0.85, 7.2 / opr))
                for idx, lyr in enumerate(layers):
                    if isinstance(lyr, StaticLayer):
                        a_im = np.asarray(lyr.image.convert("RGBA")).astype(np.float32)
                        a_im[:, :, :3] = np.clip(a_im[:, :, :3] * dim_k, 0, 255)
                        layers[idx] = StaticLayer(name=lyr.name, x=lyr.x, y=lyr.y, image=Image.fromarray(a_im.astype(np.uint8), mode="RGBA"))
                ir.mockup_image = render_ir_mockup(ir, target_shape_mask=dev)

    return ir


def _make_builder(theme: CalendarTheme) -> Callable[[TargetDeviceProfile, str, bool], KlokFaceIR]:
    def _build(dev: TargetDeviceProfile, lang: str = "en", aod: bool = False) -> KlokFaceIR:
        return build_monochrome_calendar(theme, dev, lang=lang, aod=aod)

    return _build


for _cal_theme in CALENDAR_THEMES:
    PROCEDURAL_ADAPTERS[_cal_theme.slug] = _make_builder(_cal_theme)


# ---------------------------------------------------------------------------
# Daily Color-Shifting Monochrome Dark Calendar (All 14 Night Lume Hues)
# ---------------------------------------------------------------------------
CALENDAR_DAILY_ROTATION: tuple[CalendarTheme, ...] = (
    CALENDAR_THEME_BY_SLUG["calendar_red"],       # Day 1, 15, 29
    CALENDAR_THEME_BY_SLUG["calendar_cyan"],      # Day 2, 16, 30
    CALENDAR_THEME_BY_SLUG["calendar_amber"],     # Day 3, 17, 31
    CALENDAR_THEME_BY_SLUG["calendar_green"],     # Day 4, 18 (canonical preview!)
    CALENDAR_THEME_BY_SLUG["calendar_lavender"],  # Day 5, 19
    CALENDAR_THEME_BY_SLUG["calendar_orange"],    # Day 6, 20
    CALENDAR_THEME_BY_SLUG["calendar_sky"],       # Day 7, 21
    CALENDAR_THEME_BY_SLUG["calendar_yellow"],    # Day 8, 22
    CALENDAR_THEME_BY_SLUG["calendar_pink"],      # Day 9, 23
    CALENDAR_THEME_BY_SLUG["calendar_aqua"],      # Day 10, 24
    CALENDAR_THEME_BY_SLUG["calendar_white"],     # Day 11, 25
    CALENDAR_THEME_BY_SLUG["calendar_lime"],      # Day 12, 26
    CALENDAR_THEME_BY_SLUG["calendar_seafoam"],   # Day 13, 27
    CALENDAR_THEME_BY_SLUG["calendar_ice"],       # Day 14, 28
)

_DAILY_CAL_CACHE: dict[tuple[int, int, str, int, str, bool, int, int], list[Image.Image]] = {}
_DAILY_CAL_CACHE_MAX = 24


def _text_mask(
    text: str,
    cell: tuple[int, int],
    font_px: float,
    weight: int = 720,
    align: str = "center",
    ref_glyph: str = "0H",
    locale_code: str | None = None,
) -> np.ndarray:
    """Return float32 [0..1] anti-aliased 4x-SS alpha mask of shape (cell_h, cell_w)."""
    im = _text_cell(text, cell, font_px, (255, 255, 255, 255), weight=weight, align=align, ref_glyph=ref_glyph, locale_code=locale_code)
    return np.asarray(im)[:, :, 3].astype(np.float32) / 255.0


def _day_masks(
    day_num: int,
    cell_w: int,
    cell_h: int,
    font_px: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Return `(normal_alpha, pill_alpha)` float32 [0..1] masks for a calendar day cell."""
    w, h = max(6, int(cell_w)), max(6, int(cell_h))
    # Normal numeral mask
    im_n = Image.new("L", (w * SS, h * SS), 0)
    dr_n = ImageDraw.Draw(im_n)
    fn = _sf_font(font_px, weight=700)
    txt = str(day_num)
    bb = dr_n.textbbox((0, 0), txt, font=fn)
    hb = dr_n.textbbox((0, 0), "0", font=fn)
    tx = (w * SS - (bb[2] - bb[0])) / 2.0 - bb[0]
    ty = (h * SS - (hb[3] - hb[1])) / 2.0 - hb[1]
    dr_n.text((tx, ty), txt, font=fn, fill=255)
    normal_a = np.asarray(im_n.resize((w, h), Image.Resampling.LANCZOS)).astype(np.float32) / 255.0

    # Today pill mask with crisp inverted cutout numeral (alpha=0 inside digit!)
    im_p = Image.new("L", (w * SS, h * SS), 0)
    dr_p = ImageDraw.Draw(im_p)
    pad_s = max(1.0, 1.2 * (h / 32.0)) * SS
    rad = min(w * SS - 2 * pad_s, h * SS - 2 * pad_s) / 2.0
    dr_p.rounded_rectangle([pad_s, pad_s, w * SS - pad_s, h * SS - pad_s], radius=rad, fill=255)
    fp = _sf_font(font_px, weight=780)
    bbp = dr_p.textbbox((0, 0), txt, font=fp)
    hbp = dr_p.textbbox((0, 0), "0", font=fp)
    txp = (w * SS - (bbp[2] - bbp[0])) / 2.0 - bbp[0]
    typ = (h * SS - (hbp[3] - hbp[1])) / 2.0 - hbp[1]
    dr_p.text((txp, typ), txt, font=fp, fill=0)
    pill_a = np.asarray(im_p.resize((w, h), Image.Resampling.LANCZOS)).astype(np.float32) / 255.0
    return normal_a, pill_a


def _blend_mask_rgb(canvas: np.ndarray, mask: np.ndarray, x: int, y: int, rgb: tuple[int, int, int]) -> None:
    """Alpha-blend a solid RGB tone onto an `(H, W, 3)` float32 canvas using `mask` [0..1]."""
    mh, mw = mask.shape
    ch, cw = canvas.shape[:2]
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(cw, x + mw)
    y1 = min(ch, y + mh)
    if x1 <= x0 or y1 <= y0:
        return
    a = mask[y0 - y : y1 - y, x0 - x : x1 - x, None]
    col = np.array(rgb, dtype=np.float32)[None, None, :]
    canvas[y0:y1, x0:x1] = canvas[y0:y1, x0:x1] * (1.0 - a) + col * a


def _stencil_digit(d_char: str, cell: tuple[int, int], font_px: float) -> Image.Image:
    """Pure-black alpha-cutout stencil digit (`R=G=B=0, A=255-glyph_alpha`)."""
    w, h = max(2, int(cell[0])), max(2, int(cell[1]))
    im = _text_cell(d_char, (w, h), font_px, (255, 255, 255, 255), weight=740, ref_glyph="0")
    ga = np.asarray(im)[:, :, 3]
    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[:, :, 3] = 255 - ga
    return Image.fromarray(out, mode="RGBA")


def build_daily_color_calendar(
    dev: TargetDeviceProfile,
    lang: str = "en",
    aod: bool = False,
) -> KlokFaceIR:
    """Daily color-shifting monochrome OLED calendar cycling all 14 Night Lume hues via `DataSource.DAY`."""
    loc = resolve_locale(lang)
    year, month = loc.year, loc.month
    days_in_month = calendar.monthrange(year, month)[1]
    weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(year, month)
    n_rows = len(weeks)

    month_label = loc.calendar_month_label
    weekdays = loc.calendar_weekdays

    w, h = dev.width, dev.height
    cx, cy = w / 2.0, h / 2.0
    D = min(w, h)
    R = D / 2.0

    # Mirror exact multi-shape layout metrics from `build_monochrome_calendar`
    if dev.is_round:
        pad = max(7.0, D * 0.028)
        r_safe = R - pad

        def chord_hw(yy: float) -> float:
            dy = abs(yy - cy)
            return math.sqrt(max(0.0, r_safe * r_safe - dy * dy))

        y_time = int(round(D * 0.055))
        t_h = max(14, int(round(D * 0.112)))
        t_dw = max(8, int(round(t_h * 0.62)))
        colon_w = max(4, int(round(t_h * 0.28)))
        t_font_px = min(t_h * 0.88, t_dw * 1.44)
        time_tot_w = t_dw * 4 + colon_w
        hx = (w - time_tot_w) // 2
        mx = hx + t_dw * 2 + colon_w

        y_mon = y_time + t_h + max(2, int(round(D * 0.008)))
        mon_h = max(12, int(round(D * 0.068)))
        mon_w = max(60, int(round(min(2.0 * chord_hw(y_mon + mon_h * 0.5) - 6.0, D * 0.64))))
        mon_x = (w - mon_w) // 2
        mon_px = mon_h * (0.94 if len(month_label) <= 7 else (0.84 if len(month_label) <= 9 else 0.70))
        mon_align = "center"

        y_wk = y_mon + mon_h + max(2, int(round(D * 0.012)))
        wk_h = max(10, int(round(D * 0.046)))
        y_grid_top = y_wk + wk_h + max(4, int(round(D * 0.016)))
        y_grid_bot = int(round(D * 0.805))
        row_pitch = (y_grid_bot - y_grid_top) / float(n_rows)

        max_hw = min(R * 0.90, chord_hw(y_wk + wk_h * 0.45))
        for r_idx, week in enumerate(weeks):
            ry_top = y_grid_top + r_idx * row_pitch + row_pitch * 0.09
            ry_bot = y_grid_top + r_idx * row_pitch + row_pitch * 0.91
            for c_idx, day_num in enumerate(week):
                if day_num == 0:
                    continue
                edge_units = abs(c_idx - 3.0) + 0.50
                for ry in (ry_top, ry_bot):
                    dy = abs(ry - cy)
                    if dy < r_safe:
                        avail_hw = math.sqrt(r_safe * r_safe - dy * dy)
                        max_hw = min(max_hw, avail_hw * (3.5 / edge_units))
        grid_w = max(84.0, 2.0 * max_hw)
        col_pitch = grid_w / 7.0
        gx0 = cx - grid_w / 2.0

        cell_w = max(8, int(round(col_pitch - max(1.0, D * 0.004))))
        cell_h = max(8, int(round(min(row_pitch * 0.84, col_pitch * 0.82))))
        day_font_px = max(8.5, min(cell_h * 0.78, cell_w * 0.58))
        wk_font_px = max(7.5, min(wk_h * 0.88, col_pitch * 0.46))

        yr_h = max(9, int(round(D * 0.048)))
        yr_w = max(34, int(round(D * 0.22)))
        yr_y = int(round(D * 0.842))
        yr_x = (w - yr_w) // 2
        yr_px = yr_h * 0.92
    elif dev.is_pill:
        pad_x = max(4.0, w * 0.03)
        grid_w = w - 2.0 * pad_x
        col_pitch = grid_w / 7.0
        gx0 = pad_x

        y_time = int(round(h * 0.14))
        t_h = max(18, int(round(w * 0.22)))
        t_dw = max(10, int(round(t_h * 0.62)))
        colon_w = max(5, int(round(t_h * 0.26)))
        t_font_px = min(t_h * 0.88, t_dw * 1.44)
        time_tot_w = t_dw * 4 + colon_w
        hx = (w - time_tot_w) // 2
        mx = hx + t_dw * 2 + colon_w

        y_mon = y_time + t_h + 6
        mon_h = max(14, int(round(w * 0.14)))
        mon_w = int(round(grid_w))
        mon_x = int(round(gx0))
        mon_px = mon_h * 0.88
        mon_align = "center"

        y_wk = y_mon + mon_h + 10
        wk_h = max(12, int(round(col_pitch * 0.66)))
        y_grid_top = y_wk + wk_h + 6
        row_pitch = max(22.0, min(col_pitch * 1.18, (h * 0.78 - y_grid_top) / float(n_rows)))

        cell_w = max(12, int(round(col_pitch - 1.5)))
        cell_h = max(14, int(round(row_pitch * 0.80)))
        day_font_px = max(9.0, min(cell_h * 0.66, cell_w * 0.54))
        wk_font_px = max(7.5, min(wk_h * 0.82, col_pitch * 0.44))

        yr_h = max(12, int(round(w * 0.085)))
        yr_w = int(round(grid_w))
        yr_y = int(round(y_grid_top + n_rows * row_pitch + 10))
        yr_x = int(round(gx0))
        yr_px = yr_h * 0.86
    else:
        pad_x = max(5.0, w * 0.032)
        top_pad_x = max(pad_x, dev.corner_radius * 0.42)
        grid_w = w - 2.0 * pad_x
        col_pitch = grid_w / 7.0
        gx0 = pad_x

        y_top = max(8, int(round(max(h * 0.040, dev.corner_radius * 0.14))))
        t_h = max(14, int(round(h * 0.086)))
        t_dw = max(8, int(round(min(t_h * 0.62, w * 0.054))))
        colon_w = max(4, int(round(t_dw * 0.44)))
        t_font_px = max(9.0, min(t_h * 0.88, t_dw * 1.44))
        time_tot_w = t_dw * 4 + colon_w
        y_time = y_top + 2
        hx = int(round(w - top_pad_x - time_tot_w))
        mx = hx + t_dw * 2 + colon_w

        mon_h = max(14, int(round(t_h * 1.06)))
        mon_w = max(40, int(round(hx - top_pad_x - 6)))
        mon_x = int(round(top_pad_x))
        y_mon = y_top
        mon_px = max(10.0, min(mon_h * 0.90, mon_w * (0.24 if len(month_label) <= 7 else (0.19 if len(month_label) <= 9 else 0.16))))
        mon_align = "left"

        y_wk = y_top + mon_h + max(4, int(round(h * 0.025)))
        wk_h = max(10, int(round(h * 0.064)))
        y_grid_top = y_wk + wk_h + max(5, int(round(h * 0.032)))
        y_grid_bot = int(round(h * 0.905))
        row_pitch = (y_grid_bot - y_grid_top) / float(n_rows)

        cell_w = max(8, int(round(col_pitch - max(1.0, w * 0.008))))
        cell_h = max(8, int(round(min(row_pitch * 0.78, col_pitch * 0.80))))
        day_font_px = max(7.5, min(cell_h * 0.74, cell_w * 0.54))
        wk_font_px = max(6.5, min(wk_h * 0.76, col_pitch * 0.42))

        yr_h = max(9, int(round(h * 0.048)))
        yr_w = max(28, int(round(col_pitch * 1.75)))
        yr_y = int(round(h * 0.922))
        yr_x = int(round(gx0 + 5.25 * col_pitch - yr_w / 2.0))
        yr_px = yr_h * 0.88

    # Stencil HH:MM digits (pure black alpha-cutout over daily-colored Layer 0 boxes!)
    stencil_digits = [_stencil_digit(str(i), (t_dw, t_h), t_font_px) for i in range(10)]

    # Render daily full-canvas frames (cached per geometry/locale/aod/month)
    cache_key = (w, h, dev.shape, dev.corner_radius, loc.cache_key, aod)
    if cache_key in _DAILY_CAL_CACHE:
        daily_frames = [im.copy() for im in _DAILY_CAL_CACHE[cache_key]]
    else:
        mon_mask = _text_mask(month_label, (mon_w, mon_h), mon_px, weight=740, align=mon_align, ref_glyph="Ag", locale_code=loc.code)
        yr_mask = _text_mask(str(year), (yr_w, yr_h), yr_px, weight=640, align="center")

        # Weekday header masks (weekdays vs weekend)
        im_wk_wd = Image.new("L", (w * SS, h * SS), 0)
        im_wk_we = Image.new("L", (w * SS, h * SS), 0)
        dr_wd = ImageDraw.Draw(im_wk_wd)
        dr_we = ImageDraw.Draw(im_wk_we)
        for col, lbl in enumerate(weekdays):
            cx_col = (gx0 + (col + 0.5) * col_pitch) * SS
            cy_wk = (y_wk + wk_h * 0.42) * SS
            disp = shape_text(lbl)
            is_nl = detect_script(disp) != "latin"
            eff_px = wk_font_px
            f_wk = _sf_font(eff_px, weight=700, text=disp, locale_code=loc.code)
            bb = dr_wd.textbbox((0, 0), disp, font=f_wk)
            max_col_w = col_pitch * 0.88 * SS
            if bb[2] - bb[0] > max_col_w and bb[2] > bb[0]:
                eff_px = max(5.0, eff_px * max_col_w / (bb[2] - bb[0]))
                f_wk = _sf_font(eff_px, weight=700, text=disp, locale_code=loc.code)
                bb = dr_wd.textbbox((0, 0), disp, font=f_wk)
            if is_nl:
                ty_w = cy_wk - (bb[3] - bb[1]) / 2.0 - bb[1]
            else:
                hb = dr_wd.textbbox((0, 0), "Pt", font=f_wk)
                ty_w = cy_wk - (hb[3] - hb[1]) / 2.0 - hb[1]
            tx_w = cx_col - (bb[2] - bb[0]) / 2.0 - bb[0]
            (dr_we if col >= 5 else dr_wd).text((tx_w, ty_w), disp, font=f_wk, fill=255)
        wk_wd_mask = np.asarray(im_wk_wd.resize((w, h), Image.Resampling.LANCZOS)).astype(np.float32) / 255.0
        wk_we_mask = np.asarray(im_wk_we.resize((w, h), Image.Resampling.LANCZOS)).astype(np.float32) / 255.0

        # Hairline divider mask
        im_div = Image.new("L", (w * SS, h * SS), 0)
        div_y = int(round((y_wk + wk_h) * SS))
        div_h = max(2, int(round(1.2 * (D / 320.0) * SS)))
        ImageDraw.Draw(im_div).rectangle(
            [int(round((gx0 + 2.0) * SS)), div_y, int(round((gx0 + grid_w - 2.0) * SS)), div_y + div_h],
            fill=255,
        )
        div_mask = np.asarray(im_div.resize((w, h), Image.Resampling.LANCZOS)).astype(np.float32) / 255.0

        # Colon mask
        im_col = Image.new("L", (colon_w * SS, t_h * SS), 0)
        cdr = ImageDraw.Draw(im_col)
        rd = max(1.6, min(colon_w, t_h) * 0.22) * SS
        ccx = colon_w * SS / 2.0
        for fy in (0.33, 0.67):
            cdr.ellipse([ccx - rd, t_h * SS * fy - rd, ccx + rd, t_h * SS * fy + rd], fill=255)
        colon_mask = np.asarray(im_col.resize((colon_w, t_h), Image.Resampling.LANCZOS)).astype(np.float32) / 255.0

        # Day cell positions and reusable masks
        day_specs: list[tuple[int, int, int, bool, np.ndarray, np.ndarray]] = []
        for r_idx, week in enumerate(weeks):
            ry_c = y_grid_top + (r_idx + 0.5) * row_pitch
            for c_idx, day_num in enumerate(week):
                if day_num == 0:
                    continue
                is_wkend = c_idx >= 5
                cx_c = gx0 + (c_idx + 0.5) * col_pitch
                px_day = int(round(cx_c - cell_w / 2.0))
                py_day = int(round(ry_c - cell_h / 2.0))
                n_a, p_a = _day_masks(day_num, cell_w, cell_h, day_font_px)
                day_specs.append((day_num, px_day, py_day, is_wkend, n_a, p_a))

        # Inset colored backdrop boxes strictly inside HH and MM (1px black margin guarantees ZERO fringe!)
        hh_box = (hx + 1, y_time + 1, hx + t_dw * 2 - 2, y_time + t_h - 2)
        mm_box = (mx + 1, y_time + 1, mx + t_dw * 2 - 2, y_time + t_h - 2)

        # Precompute stencil composite mask for OPR verification on AOD frames
        st_union = np.zeros((h, w), dtype=np.float32)
        for bx_pos in (hx, hx + t_dw, mx, mx + t_dw):
            # Reference "8" coverage estimate only; exact dimming uses mockup below
            pass
        del st_union

        daily_frames = []
        for today_d in range(1, days_in_month + 1):
            t_day = CALENDAR_DAILY_ROTATION[(today_d - 1) % len(CALENDAR_DAILY_ROTATION)]
            g = t_day.glow
            if aod:
                c_time = _shade(g, 0.58)[:3]
                c_hdr = _shade(g, 0.50)[:3]
                c_pill = _shade(g, 0.46)[:3]
                c_future = _shade(g, 0.40)[:3]
                c_wk_fg = _shade(g, 0.34)[:3]
                c_wk_end = _shade(g, 0.24)[:3]
                c_past = _shade(g, 0.16)[:3]
                c_div = _shade(g, 0.14)[:3]
                c_year = _shade(g, 0.16)[:3]
            else:
                c_time = _shade(g, 1.00)[:3]
                c_hdr = _shade(g, 1.00)[:3]
                c_pill = _shade(g, 1.00)[:3]
                c_future = _shade(g, 0.86)[:3]
                c_wk_fg = _shade(g, 0.72)[:3]
                c_wk_end = _shade(g, 0.50)[:3]
                c_past = _shade(g, 0.28)[:3]
                c_div = _shade(g, 0.24)[:3]
                c_year = _shade(g, 0.28)[:3]

            buf = np.zeros((h, w, 3), dtype=np.float32)
            # Solid monochrome backdrops behind HH & MM stencil digits
            if hh_box[2] > hh_box[0] and hh_box[3] > hh_box[1]:
                buf[hh_box[1] : hh_box[3] + 1, hh_box[0] : hh_box[2] + 1] = c_time
            if mm_box[2] > mm_box[0] and mm_box[3] > mm_box[1]:
                buf[mm_box[1] : mm_box[3] + 1, mm_box[0] : mm_box[2] + 1] = c_time

            _blend_mask_rgb(buf, colon_mask, hx + t_dw * 2, y_time, c_time)
            _blend_mask_rgb(buf, mon_mask, mon_x, y_mon, c_hdr)
            _blend_mask_rgb(buf, wk_wd_mask, 0, 0, c_wk_fg)
            _blend_mask_rgb(buf, wk_we_mask, 0, 0, c_wk_end)
            _blend_mask_rgb(buf, div_mask, 0, 0, c_div)
            _blend_mask_rgb(buf, yr_mask, yr_x, yr_y, c_year)

            for day_num, px_d, py_d, is_wkend, n_a, p_a in day_specs:
                if day_num == today_d:
                    _blend_mask_rgb(buf, p_a, px_d, py_d, c_pill)
                elif day_num < today_d:
                    _blend_mask_rgb(buf, n_a, px_d, py_d, c_past)
                else:
                    _blend_mask_rgb(buf, n_a, px_d, py_d, c_wk_end if is_wkend else c_future)

            rgba = np.empty((h, w, 4), dtype=np.uint8)
            rgba[:, :, :3] = np.clip(buf + 0.5, 0, 255).astype(np.uint8)
            rgba[:, :, 3] = 255
            daily_frames.append(Image.fromarray(rgba, mode="RGBA"))

        if len(_DAILY_CAL_CACHE) >= _DAILY_CAL_CACHE_MAX:
            _DAILY_CAL_CACHE.pop(next(iter(_DAILY_CAL_CACHE)))
        _DAILY_CAL_CACHE[cache_key] = [im.copy() for im in daily_frames]

    layers: list[Layer] = [
        ImageListLayer(
            name="daily_calendar",
            source=DataSource.DAY,
            x=0,
            y=0,
            frames=daily_frames,
            values_ranges=list(range(1, days_in_month + 1)),
        ),
        DigitalNumberLayer(
            name="hour",
            source=DataSource.HOUR,
            x=hx,
            y=y_time,
            digits=stencil_digits,
            max_digits=2,
            align=TextAlign.LEFT,
            zero_pad=True,
            spacing=0,
        ),
        DigitalNumberLayer(
            name="minute",
            source=DataSource.MINUTE,
            x=mx,
            y=y_time,
            digits=stencil_digits,
            max_digits=2,
            align=TextAlign.LEFT,
            zero_pad=True,
            spacing=0,
        ),
    ]

    ir = KlokFaceIR(
        slug="calendar_daily",
        face_id="88260973",
        title="Calendar Daily AOD" if aod else "Calendar Daily",
        lang=loc.code,
        category="Monochrome Calendar",
        strap="black",
        canvas_width=w,
        canvas_height=h,
        corner_radius=dev.corner_radius,
        background_color=C_BLACK,
        layers=layers,
    )
    ir.mockup_image = render_ir_mockup(ir, target_shape_mask=dev)

    if aod:
        arr = np.asarray(ir.mockup_image.convert("RGBA"))
        m = arr[:, :, 3] > 20
        if m.any():
            luma = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]) / 255.0
            opr = float(luma[m].mean() * 100.0)
            if opr > 9.5:
                dim_k = max(0.35, min(0.85, 7.2 / opr))
                dimmed = []
                for fr in daily_frames:
                    fa = np.asarray(fr.convert("RGBA")).astype(np.float32)
                    fa[:, :, :3] = np.clip(fa[:, :, :3] * dim_k, 0, 255)
                    dimmed.append(Image.fromarray(fa.astype(np.uint8), mode="RGBA"))
                layers[0] = ImageListLayer(
                    name="daily_calendar",
                    source=DataSource.DAY,
                    x=0,
                    y=0,
                    frames=dimmed,
                    values_ranges=list(range(1, days_in_month + 1)),
                )
                ir.mockup_image = render_ir_mockup(ir, target_shape_mask=dev)

    return ir


PROCEDURAL_ADAPTERS["calendar_daily"] = build_daily_color_calendar
