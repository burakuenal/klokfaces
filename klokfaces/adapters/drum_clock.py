"""
Native Multi-Shape Procedural Adapters for the Klokwork Calendar-Drum Collection (30 Editions):
  - 16 Dark OLED Editions (`drum_crimson`, `drum_gold`, `drum_orange`..`drum_white`, `drum_hourly_dark`)
  - 14 Daytime Colored Editions (`drum_day_mint`, `drum_day_white`..`drum_day_noir`, `drum_hourly_light`)

Exact geometry, 3x5 geometric block numerals & letters (including Turkish Ç/Ş cedillas),
and exact Dark & Daytime color palettes ported directly from `klokwork` (`KlokworkClockView.java`,
`web-remote/index.html`, and `watchfaces/pebble_red/build_pebble_red.py`):
  - Row 0 (y=0..40)    : Gradient-faded peeking "SAAT" (TR) / "TIME" (EN)
  - Row 1 (y=56..116)  : LIVE DD.MM (54x60 digits + 12x12 baseline dot)
  - Row 2 (y=136..224) : Full-width flat solid colored band + LIVE HH:MM in auto-contrast ink
  - Row 3 (y=240..312) : LIVE 4-letter weekday (TR: PAZR/PAZT/SALI/ÇARŞ/PERŞ/CUMA/CMRT · EN: SUND..SATU)
  - Row 4 (y=320..360) : Gradient-faded peeking year (2026)

Natively adapts to `rect`, `round`, `pill` (bold stacked HH / MM vertical drum), and `< 8%` OPR OLED AOD
across all 12 store-free smartwatch ecosystems.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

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
from klokfaces.core.layout import register_procedural_adapter, render_ir_mockup
from klokfaces.core.locales import resolve_locale
from klokfaces.core.text_shaping import detect_script, resolve_font, shape_text

_CONTINUOUS_WORD_SCRIPTS = frozenset(("arabic", "hebrew", "devanagari", "thai"))

C_BLACK = (0, 0, 0, 255)
C_WHITE = (255, 255, 255, 255)
C_TRANSPARENT = (0, 0, 0, 0)
C_CRIMSON = (188, 40, 42)
C_DIM_HI_DARK = (88, 90, 96)
C_DIM_LO_DARK = (31, 32, 34)

# Strictly 0=Sunday .. 6=Saturday matching Redmi Watch 2 Lite DAY/DAY_OF_WEEK & JS getDay()
DOW_TR_4 = ["PAZR", "PAZT", "SALI", "ÇARŞ", "PERŞ", "CUMA", "CMRT"]
DOW_EN_4 = ["SUND", "MOND", "TUES", "WEDS", "THUR", "FRID", "SATU"]

GLYPHS_3X5: dict[int, list[str]] = {
    0: ["###", "#.#", "#.#", "#.#", "###"],
    1: ["##.", ".#.", ".#.", ".#.", "###"],
    2: ["###", "..#", "###", "#..", "###"],
    3: ["###", "..#", "###", "..#", "###"],
    4: ["#.#", "#.#", "###", "..#", "..#"],
    5: ["###", "#..", "###", "..#", "###"],
    6: ["###", "#..", "###", "#.#", "###"],
    7: ["###", "..#", "..#", "..#", "..#"],
    8: ["###", "#.#", "###", "#.#", "###"],
    9: ["###", "#.#", "###", "..#", "###"],
}

LETTER_GRIDS_3X5: dict[str, list[str]] = {
    "A": ["###", "#.#", "###", "#.#", "#.#"],
    "B": ["##.", "#.#", "##.", "#.#", "##."],
    "C": ["###", "#..", "#..", "#..", "###"],
    "E": ["###", "#..", "###", "#..", "###"],
    "F": ["###", "#..", "###", "#..", "#.."],
    "G": ["###", "#..", "#.#", "#.#", "###"],
    "H": ["#.#", "#.#", "###", "#.#", "#.#"],
    "J": ["..#", "..#", "..#", "#.#", "###"],
    "K": ["#.#", "#.#", "##.", "#.#", "#.#"],
    "L": ["#..", "#..", "#..", "#..", "###"],
    "O": ["###", "#.#", "#.#", "#.#", "###"],
    "P": ["###", "#.#", "###", "#..", "#.."],
    "Q": ["###", "#.#", "#.#", "###", "..#"],
    "S": ["###", "#..", "###", "..#", "###"],
    "U": ["#.#", "#.#", "#.#", "#.#", "###"],
    "V": ["#.#", "#.#", "#.#", "#.#", ".#."],
    "X": ["#.#", "#.#", ".#.", "#.#", "#.#"],
    "Y": ["#.#", "#.#", ".#.", ".#.", ".#."],
}

# Diacritic decomposition -> (base_letter, accent_type)
_DIACRITICS: dict[str, tuple[str, str]] = {
    "Ç": ("C", "cedilla"),
    "Ş": ("S", "cedilla"),
    "Ą": ("A", "cedilla"),
    "Ğ": ("G", "breve"),
    "İ": ("I", "dot"),
    "Ö": ("O", "umlaut"),
    "Ü": ("U", "umlaut"),
    "Ä": ("A", "umlaut"),
    "Á": ("A", "acute"),
    "É": ("E", "acute"),
    "Í": ("I", "acute"),
    "Ó": ("O", "acute"),
    "Ú": ("U", "acute"),
    "Ś": ("S", "acute"),
    "Ź": ("Z", "acute"),
    "À": ("A", "grave"),
    "È": ("E", "grave"),
    "Â": ("A", "circumflex"),
    "Ê": ("E", "circumflex"),
    "Ô": ("O", "circumflex"),
    "Ñ": ("N", "tilde"),
    "Ż": ("Z", "dot"),
    "Ł": ("L", "slash"),
}

def _paste_glyph_mask(
    dr: ImageDraw.ImageDraw,
    mask_im: Image.Image,
    px: int,
    py: int,
    fill: tuple[int, int, int, int] | int,
) -> None:
    target = dr._image
    if isinstance(fill, int):
        scaled = mask_im if fill == 255 else mask_im.point(lambda v: int(v * fill / 255))
        target.paste(scaled, (px, py), mask_im)
    else:
        solid = Image.new("RGBA", mask_im.size, fill)
        target.paste(solid, (px, py), mask_im)


def _draw_ttf_glyph_s(
    dr: ImageDraw.ImageDraw,
    ox: float,
    oy: float,
    s: float,
    ch: str,
    x0: float,
    y0: float,
    fill: tuple[int, int, int, int] | int,
    *,
    locale_code: str | None = None,
) -> None:
    """Bold supersampled TrueType glyph renderer for Cyrillic, Greek, Japanese, Korean, and Chinese."""
    box_w = max(4, int(round(58.0 * s)))
    box_h = max(6, int(round(64.0 * s)))
    ss = 2
    sw, sh = box_w * ss, box_h * ss
    font_sz = max(8.0, sh * 0.96)
    font = resolve_font(ch, font_sz, style="block", weight=860, locale_code=locale_code)
    g_im = Image.new("L", (sw, sh), 0)
    gdr = ImageDraw.Draw(g_im)
    bb = gdr.textbbox((0, 0), ch, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    if tw > 0 and th > 0 and (tw > sw * 0.96 or th > sh * 0.96):
        fit = min((sw * 0.96) / tw, (sh * 0.96) / th)
        font = resolve_font(ch, max(6.0, font_sz * fit), style="block", weight=860, locale_code=locale_code)
        bb = gdr.textbbox((0, 0), ch, font=font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
    gdr.text(((sw - tw) / 2.0 - bb[0], (sh - th) / 2.0 - bb[1]), ch, font=font, fill=255)
    g_out = g_im.resize((box_w, box_h), Image.Resampling.LANCZOS)
    _paste_glyph_mask(dr, g_out, int(round(ox + x0 * s)), int(round(oy + y0 * s)), fill)


def _draw_continuous_word_s(
    dr: ImageDraw.ImageDraw,
    ox: float,
    oy: float,
    s: float,
    word: str,
    y0: float,
    fill: tuple[int, int, int, int] | int,
    *,
    locale_code: str | None = None,
) -> None:
    """Render cursive/connected scripts (Arabic, Hebrew, Devanagari, Thai) as one shaped word across the row."""
    display = shape_text(word)
    row_w = max(12, int(round(298.0 * s)))
    row_h = max(8, int(round(64.0 * s)))
    ss = 2
    sw, sh = row_w * ss, row_h * ss
    font_sz = max(8.0, sh * 0.92)
    font = resolve_font(display, font_sz, style="block", weight=860, locale_code=locale_code)
    g_im = Image.new("L", (sw, sh), 0)
    gdr = ImageDraw.Draw(g_im)
    bb = gdr.textbbox((0, 0), display, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    if tw > 0 and th > 0 and (tw > sw * 0.94 or th > sh * 0.94):
        fit = min((sw * 0.94) / tw, (sh * 0.94) / th)
        font = resolve_font(display, max(6.0, font_sz * fit), style="block", weight=860, locale_code=locale_code)
        bb = gdr.textbbox((0, 0), display, font=font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
    gdr.text(((sw - tw) / 2.0 - bb[0], (sh - th) / 2.0 - bb[1]), display, font=font, fill=255)
    g_out = g_im.resize((row_w, row_h), Image.Resampling.LANCZOS)
    _paste_glyph_mask(dr, g_out, int(round(ox + 11.0 * s)), int(round(oy + y0 * s)), fill)


def _stat_xs_for_word(word: str) -> list[float]:
    """Use exact 4-column positions for 4-char words; center shorter words cleanly across 4 columns."""
    n = min(4, len(word))
    if n >= 4:
        return [11.0, 91.0, 171.0, 251.0]
    if n == 3:
        return [51.0, 131.0, 211.0]
    if n == 2:
        return [91.0, 171.0]
    if n == 1:
        return [131.0]
    return []


def _blend_rgb(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    u = 1.0 - t
    return (
        max(0, min(255, int(round(c1[0] * u + c2[0] * t)))),
        max(0, min(255, int(round(c1[1] * u + c2[1] * t)))),
        max(0, min(255, int(round(c1[2] * u + c2[2] * t)))),
    )


def _rel_lum(c: tuple[int, int, int]) -> float:
    def lin(v: int) -> float:
        x = v / 255.0
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2])


def _rgba(rgb: tuple[int, int, int], a: int = 255) -> tuple[int, int, int, int]:
    return (rgb[0], rgb[1], rgb[2], a)


@dataclass(frozen=True)
class DrumTheme:
    slug: str
    title: str
    preview_name: str
    wf_id: str
    is_dark: bool
    strap: str
    bg: tuple[int, int, int]
    main_ink: tuple[int, int, int]
    band: tuple[int, int, int]
    band_ink: tuple[int, int, int]
    dim_hi: tuple[int, int, int]
    dim_lo: tuple[int, int, int]


def _make_dark_drum(
    slug: str,
    title: str,
    preview_name: str,
    wf_id: str,
    band: tuple[int, int, int],
    *,
    force_white_band_ink: bool = False,
) -> DrumTheme:
    band_ink = (255, 255, 255) if (force_white_band_ink or _rel_lum(band) < 0.28) else (0, 0, 0)
    return DrumTheme(
        slug=slug,
        title=title,
        preview_name=preview_name,
        wf_id=wf_id,
        is_dark=True,
        strap="black",
        bg=(0, 0, 0),
        main_ink=(255, 255, 255),
        band=band,
        band_ink=band_ink,
        dim_hi=C_DIM_HI_DARK,
        dim_lo=C_DIM_LO_DARK,
    )


def _make_day_drum(
    slug: str,
    title: str,
    preview_name: str,
    wf_id: str,
    strap: str,
    bg: tuple[int, int, int],
    main_ink: tuple[int, int, int],
    band: tuple[int, int, int],
) -> DrumTheme:
    band_ink = (255, 255, 255) if (band == C_CRIMSON or _rel_lum(band) < 0.28) else (0, 0, 0)
    return DrumTheme(
        slug=slug,
        title=title,
        preview_name=preview_name,
        wf_id=wf_id,
        is_dark=False,
        strap=strap,
        bg=bg,
        main_ink=main_ink,
        band=band,
        band_ink=band_ink,
        dim_hi=_blend_rgb(bg, main_ink, 0.34),
        dim_lo=_blend_rgb(bg, main_ink, 0.11),
    )


# 15 Static Dark OLED Drum Themes (Iconic Crimson + Gold + 13 Klokwork Night Lume bands)
DRUM_DARK_THEMES: dict[str, DrumTheme] = {
    t.slug: t
    for t in [
        _make_dark_drum("drum_crimson", "Drum Crimson", "Drum_Crimson", "88260917", C_CRIMSON, force_white_band_ink=True),
        _make_dark_drum("drum_gold", "Drum Gold", "Drum_Gold", "88260919", (206, 168, 72)),
        _make_dark_drum("drum_orange", "Drum Orange", "Drum_Orange", "88260981", (255, 149, 14)),
        _make_dark_drum("drum_lavender", "Drum Lavender", "Drum_Lavender", "88260982", (182, 175, 255)),
        _make_dark_drum("drum_pink", "Drum Pink", "Drum_Pink", "88260983", (255, 165, 196)),
        _make_dark_drum("drum_seafoam", "Drum Seafoam", "Drum_Seafoam", "88260984", (149, 216, 195)),
        _make_dark_drum("drum_sky", "Drum Sky", "Drum_Sky", "88260985", (124, 229, 255)),
        _make_dark_drum("drum_cyan", "Drum Cyan", "Drum_Cyan", "88260986", (12, 244, 255)),
        _make_dark_drum("drum_amber", "Drum Amber", "Drum_Amber", "88260987", (255, 217, 168)),
        _make_dark_drum("drum_green", "Drum Green", "Drum_Green", "88260988", (42, 255, 39)),
        _make_dark_drum("drum_aqua", "Drum Aqua", "Drum_Aqua", "88260989", (11, 255, 209)),
        _make_dark_drum("drum_yellow", "Drum Yellow", "Drum_Yellow", "88260990", (255, 236, 82)),
        _make_dark_drum("drum_lime", "Drum Lime", "Drum_Lime", "88260991", (161, 255, 181)),
        _make_dark_drum("drum_ice", "Drum Ice", "Drum_Ice", "88260992", (126, 255, 255)),
        _make_dark_drum("drum_white", "Drum White", "Drum_White", "88260993", (255, 255, 255)),
    ]
}

# 13 Static Daytime Colored Drum Themes (Exact Klokwork STUDIO_PALETTES + PEBBLE_LIGHT_BANDS)
DRUM_DAY_THEMES: dict[str, DrumTheme] = {
    t.slug: t
    for t in [
        _make_day_drum("drum_day_mint", "Drum Day Mint", "Drum_Day_Mint", "88261001", "cream", (190, 241, 242), (31, 76, 89), (31, 76, 89)),
        _make_day_drum("drum_day_white", "Drum Day White", "Drum_Day_White", "88261002", "cream", (255, 255, 255), (46, 47, 48), C_CRIMSON),
        _make_day_drum("drum_day_mist", "Drum Day Mist", "Drum_Day_Mist", "88261003", "black", (182, 197, 205), (34, 55, 69), C_CRIMSON),
        _make_day_drum("drum_day_navy", "Drum Day Navy", "Drum_Day_Navy", "88261004", "black", (26, 45, 82), (222, 253, 242), C_CRIMSON),
        _make_day_drum("drum_day_green", "Drum Day Green", "Drum_Day_Green", "88261005", "black", (14, 130, 81), (189, 252, 81), (9, 75, 46)),
        _make_day_drum("drum_day_cyan", "Drum Day Cyan", "Drum_Day_Cyan", "88261006", "black", (14, 173, 230), (255, 255, 255), (12, 68, 118)),
        _make_day_drum("drum_day_peach", "Drum Day Peach", "Drum_Day_Peach", "88261007", "cream", (241, 190, 157), (75, 30, 11), (92, 35, 13)),
        _make_day_drum("drum_day_yellow", "Drum Day Yellow", "Drum_Day_Yellow", "88261008", "black", (255, 205, 14), (65, 11, 8), (65, 11, 8)),
        _make_day_drum("drum_day_cream", "Drum Day Cream", "Drum_Day_Cream", "88261009", "cream", (237, 218, 170), (74, 54, 25), C_CRIMSON),
        _make_day_drum("drum_day_sage", "Drum Day Sage", "Drum_Day_Sage", "88261010", "cream", (196, 210, 177), (41, 58, 25), (41, 58, 25)),
        _make_day_drum("drum_day_lavender", "Drum Day Lavender", "Drum_Day_Lavender", "88261011", "cream", (208, 213, 242), (56, 65, 115), (56, 65, 115)),
        _make_day_drum("drum_day_slate", "Drum Day Slate", "Drum_Day_Slate", "88261012", "black", (83, 84, 88), (255, 255, 255), C_CRIMSON),
        _make_day_drum("drum_day_noir", "Drum Day Noir", "Drum_Day_Noir", "88261013", "black", (36, 37, 39), (255, 255, 255), C_CRIMSON),
    ]
}

ALL_STATIC_DRUM_THEMES: dict[str, DrumTheme] = {**DRUM_DARK_THEMES, **DRUM_DAY_THEMES}

# 12 high-contrast Dark Night Lume bands for `drum_hourly_dark` (ALL share crisp #000000 band ink!)
HOURLY_DARK_BANDS: list[tuple[int, int, int]] = [
    (255, 149, 14),   # 00: Orange
    (182, 175, 255),  # 01: Lavender
    (255, 165, 196),  # 02: Pink
    (149, 216, 195),  # 03: Seafoam
    (124, 229, 255),  # 04: Sky
    (12, 244, 255),   # 05: Cyan
    (255, 217, 168),  # 06: Amber
    (42, 255, 39),    # 07: Green
    (11, 255, 209),   # 08: Aqua
    (255, 236, 82),   # 09: Yellow
    (161, 255, 181),  # 10: Lime
    (126, 255, 255),  # 11: Ice
]

# 12 light-shell Klokwork daytime palettes for `drum_hourly_light` (ALL share dark main ink + #FFFFFF band ink!)
HOURLY_LIGHT_STOPS: list[tuple[tuple[int, int, int], tuple[int, int, int]]] = [
    ((190, 241, 242), (31, 76, 89)),    # 00: Mint
    ((255, 255, 255), C_CRIMSON),       # 01: White + Crimson
    ((241, 190, 157), (92, 35, 13)),    # 02: Peach
    ((255, 205, 14),  (65, 11, 8)),     # 03: Yellow
    ((237, 218, 170), C_CRIMSON),       # 04: Cream + Crimson
    ((196, 210, 177), (41, 58, 25)),    # 05: Sage
    ((208, 213, 242), (56, 65, 115)),   # 06: Lavender
    ((182, 197, 205), C_CRIMSON),       # 07: Mist + Crimson
    ((190, 241, 242), C_CRIMSON),       # 08: Mint + Crimson
    ((237, 218, 170), (74, 54, 25)),    # 09: Cream + Espresso
    ((196, 210, 177), C_CRIMSON),       # 10: Sage + Crimson
    ((208, 213, 242), C_CRIMSON),       # 11: Lavender + Crimson
]


# ---------------------------------------------------------------------------
# Razor-Sharp Klokwork 3x5 Block Glyph Renderer (Scaled to Arbitrary Canvas)
# ---------------------------------------------------------------------------
def _draw_rect_s(
    dr: ImageDraw.ImageDraw,
    ox: float,
    oy: float,
    s: float,
    rx: float,
    ry: float,
    rw: float,
    rh: float,
    fill: tuple[int, int, int, int],
) -> None:
    x1 = int(round(ox + rx * s))
    y1 = int(round(oy + ry * s))
    x2 = int(round(ox + (rx + rw) * s))
    y2 = int(round(oy + (ry + rh) * s))
    if x2 <= x1:
        x2 = x1 + 1
    if y2 <= y1:
        y2 = y1 + 1
    dr.rectangle([x1, y1, x2 - 1, y2 - 1], fill=fill)


def _draw_digit_s(
    dr: ImageDraw.ImageDraw,
    ox: float,
    oy: float,
    s: float,
    digit: int,
    x0: float,
    y0: float,
    live: bool,
    fill: tuple[int, int, int, int],
) -> None:
    dw, dh = (54, 60) if live else (58, 64)
    cw = [14, 26, 14] if live else [15, 28, 15]
    rh = [11, 13, 12, 13, 11] if live else [12, 14, 12, 14, 12]
    if digit == 1:
        stem_x0 = x0 + (20 if live else 22)
        stem_w = 14 if live else 15
        cap_pad = 5 if live else 6
        top_h = 11 if live else 12
        _draw_rect_s(dr, ox, oy, s, x0 + cap_pad, y0, (stem_x0 + stem_w) - (x0 + cap_pad), top_h, fill)
        _draw_rect_s(dr, ox, oy, s, stem_x0, y0, stem_w, dh, fill)
        _draw_rect_s(dr, ox, oy, s, x0 + cap_pad, y0 + dh - top_h, dw - cap_pad * 2, top_h, fill)
        return

    indent3 = 5 if live else 6
    xs = [x0, x0 + cw[0], x0 + cw[0] + cw[1], x0 + sum(cw)]
    cy = y0
    grid = GLYPHS_3X5[max(0, min(9, digit))]
    for r_idx, row in enumerate(grid):
        for c_idx, ch in enumerate(row):
            if ch == "#":
                lx0 = xs[c_idx]
                if digit == 3 and r_idx == 2 and c_idx == 0:
                    lx0 += indent3
                _draw_rect_s(dr, ox, oy, s, lx0, cy, xs[c_idx + 1] - lx0, rh[r_idx], fill)
        cy += rh[r_idx]


def _draw_letter_s(
    dr: ImageDraw.ImageDraw,
    ox: float,
    oy: float,
    s: float,
    ch: str,
    x0: float,
    y0: float,
    with_cedilla: bool,
    fill: tuple[int, int, int, int] | int,
    *,
    locale_code: str | None = None,
) -> None:
    if ch == " ":
        return
    if ch == ".":
        _draw_rect_s(dr, ox, oy, s, x0 + 23, y0 + 52, 12, 12, fill)
        return
    if ch == "-":
        _draw_rect_s(dr, ox, oy, s, x0 + 10, y0 + 26, 38, 12, fill)
        return
    if ch in _DIACRITICS:
        base, accent = _DIACRITICS[ch]
        _draw_letter_s(dr, ox, oy, s, base, x0, y0, False, fill)
        if with_cedilla:
            if accent == "cedilla":
                _draw_rect_s(dr, ox, oy, s, x0 + 23, y0 + 66, 12, 6, fill)
            elif accent == "dot":
                _draw_rect_s(dr, ox, oy, s, x0 + 23, y0 - 8, 12, 6, fill)
            elif accent == "umlaut":
                _draw_rect_s(dr, ox, oy, s, x0 + 14, y0 - 8, 11, 6, fill)
                _draw_rect_s(dr, ox, oy, s, x0 + 33, y0 - 8, 11, 6, fill)
            elif accent == "breve":
                _draw_rect_s(dr, ox, oy, s, x0 + 14, y0 - 9, 8, 6, fill)
                _draw_rect_s(dr, ox, oy, s, x0 + 22, y0 - 6, 14, 5, fill)
                _draw_rect_s(dr, ox, oy, s, x0 + 36, y0 - 9, 8, 6, fill)
            elif accent == "acute":
                _draw_rect_s(dr, ox, oy, s, x0 + 28, y0 - 8, 14, 6, fill)
            elif accent == "grave":
                _draw_rect_s(dr, ox, oy, s, x0 + 16, y0 - 8, 14, 6, fill)
            elif accent == "circumflex":
                _draw_rect_s(dr, ox, oy, s, x0 + 22, y0 - 10, 14, 5, fill)
                _draw_rect_s(dr, ox, oy, s, x0 + 15, y0 - 6, 10, 5, fill)
                _draw_rect_s(dr, ox, oy, s, x0 + 33, y0 - 6, 10, 5, fill)
            elif accent == "tilde":
                _draw_rect_s(dr, ox, oy, s, x0 + 14, y0 - 8, 16, 5, fill)
                _draw_rect_s(dr, ox, oy, s, x0 + 28, y0 - 6, 16, 5, fill)
            elif accent == "slash":
                _draw_rect_s(dr, ox, oy, s, x0, y0 + 26, 36, 10, fill)
        return
    if ch == "I":
        _draw_rect_s(dr, ox, oy, s, x0, y0, 58, 12, fill)
        _draw_rect_s(dr, ox, oy, s, x0 + 21, y0, 16, 64, fill)
        _draw_rect_s(dr, ox, oy, s, x0, y0 + 52, 58, 12, fill)
        return
    if ch == "T":
        _draw_rect_s(dr, ox, oy, s, x0, y0, 58, 12, fill)
        _draw_rect_s(dr, ox, oy, s, x0 + 21, y0, 16, 64, fill)
        return
    if ch == "M":
        _draw_rect_s(dr, ox, oy, s, x0, y0, 58, 12, fill)
        _draw_rect_s(dr, ox, oy, s, x0, y0, 13, 64, fill)
        _draw_rect_s(dr, ox, oy, s, x0 + 23, y0, 12, 38, fill)
        _draw_rect_s(dr, ox, oy, s, x0 + 45, y0, 13, 64, fill)
        return
    if ch == "W":
        _draw_rect_s(dr, ox, oy, s, x0, y0 + 52, 58, 12, fill)
        _draw_rect_s(dr, ox, oy, s, x0, y0, 13, 64, fill)
        _draw_rect_s(dr, ox, oy, s, x0 + 23, y0 + 26, 12, 38, fill)
        _draw_rect_s(dr, ox, oy, s, x0 + 45, y0, 13, 64, fill)
        return
    if ch == "N":
        _draw_rect_s(dr, ox, oy, s, x0, y0, 14, 64, fill)
        _draw_rect_s(dr, ox, oy, s, x0 + 44, y0, 14, 64, fill)
        _draw_rect_s(dr, ox, oy, s, x0, y0, 29, 12, fill)
        _draw_rect_s(dr, ox, oy, s, x0 + 18, y0 + 12, 13, 20, fill)
        _draw_rect_s(dr, ox, oy, s, x0 + 27, y0 + 32, 13, 20, fill)
        _draw_rect_s(dr, ox, oy, s, x0 + 29, y0 + 52, 29, 12, fill)
        return
    if ch == "D":
        _draw_rect_s(dr, ox, oy, s, x0, y0, 15, 64, fill)
        _draw_rect_s(dr, ox, oy, s, x0, y0, 48, 12, fill)
        _draw_rect_s(dr, ox, oy, s, x0 + 43, y0 + 10, 15, 44, fill)
        _draw_rect_s(dr, ox, oy, s, x0, y0 + 52, 48, 12, fill)
        return
    if ch == "R":
        _draw_rect_s(dr, ox, oy, s, x0, y0, 15, 64, fill)
        _draw_rect_s(dr, ox, oy, s, x0, y0, 58, 12, fill)
        _draw_rect_s(dr, ox, oy, s, x0 + 43, y0, 15, 26, fill)
        _draw_rect_s(dr, ox, oy, s, x0, y0 + 26, 49, 12, fill)
        _draw_rect_s(dr, ox, oy, s, x0 + 43, y0 + 38, 15, 26, fill)
        return
    if ch == "Z":
        _draw_rect_s(dr, ox, oy, s, x0, y0, 58, 12, fill)
        _draw_rect_s(dr, ox, oy, s, x0 + 43, y0 + 12, 15, 14, fill)
        _draw_rect_s(dr, ox, oy, s, x0 + 9, y0 + 26, 40, 12, fill)
        _draw_rect_s(dr, ox, oy, s, x0, y0 + 38, 15, 14, fill)
        _draw_rect_s(dr, ox, oy, s, x0, y0 + 52, 58, 12, fill)
        return

    grid = LETTER_GRIDS_3X5.get(ch)
    if not grid:
        if ch.isdigit():
            _draw_digit_s(dr, ox, oy, s, int(ch), x0, y0, False, fill)
        else:
            _draw_ttf_glyph_s(dr, ox, oy, s, ch, x0, y0, fill, locale_code=locale_code)
        return
    cw = [15, 28, 15]
    rh = [12, 14, 12, 14, 12]
    xs = [x0, x0 + cw[0], x0 + cw[0] + cw[1], x0 + sum(cw)]
    cy = y0
    for r_idx, row in enumerate(grid):
        for c_idx, cell in enumerate(row):
            if cell == "#":
                rx1 = xs[c_idx + 1]
                if ch == "E" and r_idx == 2 and c_idx == 2:
                    rx1 -= 6
                _draw_rect_s(dr, ox, oy, s, xs[c_idx], cy, rx1 - xs[c_idx], rh[r_idx], fill)
        cy += rh[r_idx]


def _render_digit_sprites(
    tile_w: int,
    tile_h: int,
    s: float,
    color: tuple[int, int, int, int],
    *,
    live: bool = True,
) -> list[Image.Image]:
    """Render 0..9 crisp transparent RGBA digit sprites with baked tile advance width."""
    dw = (54 if live else 58) * s
    dh = (60 if live else 64) * s
    lx = (tile_w - dw) * 0.5
    ly = (tile_h - dh) * 0.5
    out: list[Image.Image] = []
    for d in range(10):
        im = Image.new("RGBA", (tile_w, tile_h), C_TRANSPARENT)
        dr = ImageDraw.Draw(im)
        _draw_digit_s(dr, lx, ly, s, d, 0.0, 0.0, live, color)
        out.append(im)
    return out


def _render_faded_peek_strip(
    w: int,
    h_strip: int,
    ox: float,
    s: float,
    dim_hi: tuple[int, int, int],
    dim_lo: tuple[int, int, int],
    *,
    is_top: bool,
    word: str | None = None,
    year_digits: list[int] | None = None,
    locale_code: str = "en",
) -> Image.Image:
    """Render a vertical-gradient faded peeking strip (top SAAT/TIME or bottom YYYY) over transparent alpha."""
    mask = Image.new("L", (w, h_strip), 0)
    mdr = ImageDraw.Draw(mask)
    stat_xs = [11.0, 91.0, 171.0, 251.0]
    if word is not None:
        if detect_script(word) in _CONTINUOUS_WORD_SCRIPTS:
            _draw_continuous_word_s(mdr, ox, 0.0, s, word, -20.0, 255, locale_code=locale_code)
        else:
            w4 = word[:4]
            xs = _stat_xs_for_word(w4)
            for ch, lx in zip(w4, xs):
                _draw_letter_s(mdr, ox, 0.0, s, ch, lx, -24.0, False, 255, locale_code=locale_code)
    elif year_digits is not None:
        stat_xs = [11.0, 91.0, 171.0, 251.0]
        for i, d in enumerate(year_digits[:4]):
            _draw_digit_s(mdr, ox, 0.0, s, d, stat_xs[i], 0.0, False, 255)

    grad = Image.new("RGBA", (w, h_strip), C_TRANSPARENT)
    gdr = ImageDraw.Draw(grad)
    denom = max(1, h_strip - 1)
    for y in range(h_strip):
        t = (y / denom) if is_top else ((denom - y) / denom)
        col = _blend_rgb(dim_lo, dim_hi, t)
        gdr.line([(0, y), (w - 1, y)], fill=_rgba(col))

    out = Image.new("RGBA", (w, h_strip), C_TRANSPARENT)
    out.paste(grad, (0, 0), mask)
    return out


def _render_backdrop_rect_or_round(
    w: int,
    h: int,
    ox: float,
    oy: float,
    s: float,
    bg: tuple[int, int, int],
    main_ink: tuple[int, int, int],
    band: tuple[int, int, int],
    band_ink: tuple[int, int, int],
    dim_hi: tuple[int, int, int],
    dim_lo: tuple[int, int, int],
    header_word: str,
    cur_year: int,
    is_round: bool,
    locale_code: str = "en",
) -> Image.Image:
    canvas = Image.new("RGBA", (w, h), _rgba(bg))
    dr = ImageDraw.Draw(canvas)

    # Full-width flat solid center band (zero bevels/borders/shadows, matching KlokworkClockView!)
    band_y0 = int(round(oy + 136.0 * s))
    band_y1 = int(round(oy + 224.0 * s))
    dr.rectangle([0, band_y0, w - 1, max(band_y0, band_y1 - 1)], fill=_rgba(band))

    # Baseline "." date separator in Row 1 (154, 104, 12x12)
    _draw_rect_s(dr, ox, oy, s, 154.0, 104.0, 12.0, 12.0, _rgba(main_ink))

    # Crisp ":" time colon in Row 2 (154, 162 & 186, 12x12)
    _draw_rect_s(dr, ox, oy, s, 154.0, 162.0, 12.0, 12.0, _rgba(band_ink))
    _draw_rect_s(dr, ox, oy, s, 154.0, 186.0, 12.0, 12.0, _rgba(band_ink))

    # Row 0 dimmed peeking header word (y=0..40 in virtual coords)
    strip_h = max(8, int(round(40.0 * s)))
    if is_round:
        # On circular displays, scale peeking top/bottom rows slightly narrower so corners stay clear of circular rim
        s_peek = s * 0.86
        ox_peek = (w - 320.0 * s_peek) * 0.5
        r0 = _render_faded_peek_strip(w, strip_h, ox_peek, s_peek, dim_hi, dim_lo, is_top=True, word=header_word, locale_code=locale_code)
        r4 = _render_faded_peek_strip(w, strip_h, ox_peek, s_peek, dim_hi, dim_lo, is_top=False, year_digits=[int(c) for c in f"{cur_year:04d}"], locale_code=locale_code)
        y0_peek = max(0, int(round(oy + 6.0 * s)))
        y4_peek = min(h - strip_h, int(round(oy + 318.0 * s)))
    else:
        r0 = _render_faded_peek_strip(w, strip_h, ox, s, dim_hi, dim_lo, is_top=True, word=header_word, locale_code=locale_code)
        r4 = _render_faded_peek_strip(w, strip_h, ox, s, dim_hi, dim_lo, is_top=False, year_digits=[int(c) for c in f"{cur_year:04d}"], locale_code=locale_code)
        y0_peek = max(0, int(round(oy)))
        y4_peek = min(h - strip_h, int(round(oy + 320.0 * s)))
    canvas.alpha_composite(r0, (0, y0_peek))
    canvas.alpha_composite(r4, (0, y4_peek))
    return canvas


def _render_backdrop_pill(
    w: int,
    h: int,
    bg: tuple[int, int, int],
    main_ink: tuple[int, int, int],
    band: tuple[int, int, int],
    dim_hi: tuple[int, int, int],
    dim_lo: tuple[int, int, int],
    header_word: str,
    cur_year: int,
    band_y0: int,
    band_y1: int,
    date_dot_box: tuple[int, int, int, int],
    locale_code: str = "en",
) -> Image.Image:
    canvas = Image.new("RGBA", (w, h), _rgba(bg))
    dr = ImageDraw.Draw(canvas)
    dr.rectangle([0, band_y0, w - 1, band_y1 - 1], fill=_rgba(band))
    dx0, dy0, dx1, dy1 = date_dot_box
    dr.rectangle([dx0, dy0, dx1, dy1], fill=_rgba(main_ink))

    # Compact peeking top header & bottom year inside pill arch
    s_sm = (w * 0.72) / 320.0
    ox_sm = (w - 320.0 * s_sm) * 0.5
    sh = max(8, int(round(40.0 * s_sm)))
    r0 = _render_faded_peek_strip(w, sh, ox_sm, s_sm, dim_hi, dim_lo, is_top=True, word=header_word, locale_code=locale_code)
    r4 = _render_faded_peek_strip(w, sh, ox_sm, s_sm, dim_hi, dim_lo, is_top=False, year_digits=[int(c) for c in f"{cur_year:04d}"], locale_code=locale_code)
    canvas.alpha_composite(r0, (0, max(2, int(round(h * 0.085)))))
    canvas.alpha_composite(r4, (0, min(h - sh - 2, int(round(h * 0.875)))))
    return canvas


def _build_dow_frames(
    w: int,
    row_h: int,
    ox: float,
    s: float,
    ink: tuple[int, int, int],
    words: tuple[str, ...],
    y_offset: float = 0.0,
    locale_code: str = "en",
) -> list[Image.Image]:
    frames: list[Image.Image] = []
    for word in words:
        im = Image.new("RGBA", (w, row_h), C_TRANSPARENT)
        dr = ImageDraw.Draw(im)
        if detect_script(word) in _CONTINUOUS_WORD_SCRIPTS:
            _draw_continuous_word_s(dr, ox, 0.0, s, word, y_offset, _rgba(ink), locale_code=locale_code)
        else:
            w4 = word[:4]
            xs = _stat_xs_for_word(w4)
            for ch, lx in zip(w4, xs):
                _draw_letter_s(dr, ox, 0.0, s, ch, lx, y_offset, True, _rgba(ink), locale_code=locale_code)
        frames.append(im)
    return frames


def _build_drum_aod(
    slug: str,
    title: str,
    wf_id: str,
    strap: str,
    accent: tuple[int, int, int],
    dev: TargetDeviceProfile,
    lang: str,
) -> KlokFaceIR:
    """Burn-in-safe pure-black (< 8% OPR) OLED AOD displaying subtle dimmed HH:MM."""
    w, h = dev.width, dev.height
    is_tall_pill = dev.is_pill or (h / max(1.0, float(w)) > 1.45)

    # Ensure AOD ink is gently dimmed (~45% max brightness) so OPR stays strictly < 8%
    aod_rgb = _blend_rgb((0, 0, 0), accent if _rel_lum(accent) >= 0.14 else (200, 204, 212), 0.46)
    aod_col = _rgba(aod_rgb)

    canvas = Image.new("RGBA", (w, h), C_BLACK)
    dr = ImageDraw.Draw(canvas)
    layers: list[Layer] = []

    if is_tall_pill:
        s = (w * 0.72) / 148.0
        tile_w = max(8, int(round(74.0 * s)))
        tile_h = max(12, int(round(60.0 * s)))
        sx = (w - 2 * tile_w) // 2
        y_hr = int(round(h * 0.34))
        y_mn = int(round(h * 0.52))
        digs = _render_digit_sprites(tile_w, tile_h, s, aod_col, live=True)
        layers.append(StaticLayer(name="dial", x=0, y=0, image=canvas))
        layers.append(DigitalNumberLayer(name="hour", source=DataSource.HOUR, x=sx, y=y_hr, digits=digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        layers.append(DigitalNumberLayer(name="minute", source=DataSource.MINUTE, x=sx, y=y_mn, digits=digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
    else:
        s = (min(w, h) / 428.0) if dev.is_round else min(w / 340.0, h / 380.0)
        ox = (w - 320.0 * s) * 0.5
        tile_w = max(8, int(round(74.0 * s)))
        tile_h = max(12, int(round(60.0 * s)))
        sy = (h - tile_h) // 2
        left_x = int(round(ox))
        right_x = int(round(ox + 172.0 * s))
        oy_col = sy - 150.0 * s
        _draw_rect_s(dr, ox, oy_col, s, 154.0, 162.0, 12.0, 12.0, aod_col)
        _draw_rect_s(dr, ox, oy_col, s, 154.0, 186.0, 12.0, 12.0, aod_col)
        digs = _render_digit_sprites(tile_w, tile_h, s, aod_col, live=True)
        layers.append(StaticLayer(name="dial", x=0, y=0, image=canvas))
        layers.append(DigitalNumberLayer(name="hour", source=DataSource.HOUR, x=left_x, y=sy, digits=digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        layers.append(DigitalNumberLayer(name="minute", source=DataSource.MINUTE, x=right_x, y=sy, digits=digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))

    ir = KlokFaceIR(
        slug=slug,
        face_id=wf_id,
        title=f"{title} AOD",
        lang=lang,
        category="Drum Dark" if strap == "black" else "Drum Daytime",
        strap=strap,
        canvas_width=w,
        canvas_height=h,
        corner_radius=dev.corner_radius,
        background_color=C_BLACK,
        layers=layers,
    )
    ir.mockup_image = render_ir_mockup(ir, target_shape_mask=dev)
    return ir


def _build_drum_ir(
    slug: str,
    title: str,
    wf_id: str,
    category: str,
    strap: str,
    bg: tuple[int, int, int],
    main_ink: tuple[int, int, int],
    band: tuple[int, int, int],
    band_ink: tuple[int, int, int],
    dim_hi: tuple[int, int, int],
    dim_lo: tuple[int, int, int],
    dev: TargetDeviceProfile,
    lang: str = "en",
    aod: bool = False,
    hourly_stops: list[tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]] | None = None,
) -> KlokFaceIR:
    loc = resolve_locale(lang)
    lg = loc.code
    if aod:
        return _build_drum_aod(slug, title, wf_id, strap, band, dev, lg)

    w, h = dev.width, dev.height
    cur_year = loc.year
    header_word = loc.drum_header
    dow_words = loc.drum_weekdays
    is_tall_pill = dev.is_pill or (h / max(1.0, float(w)) > 1.45)
    layers: list[Layer] = []

    if is_tall_pill:
        # Stacked vertical 2-column Drum tailored for narrow smartbands (212x520, 192x490, 194x368)
        s_big = (w * 0.84) / 148.0
        big_tw = max(8, int(round(74.0 * s_big)))
        big_th = max(12, int(round(60.0 * s_big)))
        big_x = (w - 2 * big_tw) // 2

        band_pad = max(8, int(round(h * 0.032)))
        hh_mm_gap = max(8, int(round(h * 0.025)))
        band_h = 2 * big_th + hh_mm_gap + 2 * band_pad
        band_y0 = (h - band_h) // 2
        band_y1 = band_y0 + band_h
        y_hr = band_y0 + band_pad
        y_mn = y_hr + big_th + hh_mm_gap

        s_sm = (w * 0.88) / 320.0
        ox_sm = (w - 320.0 * s_sm) * 0.5
        sm_tw = max(6, int(round(74.0 * s_sm)))
        sm_th = max(10, int(round(60.0 * s_sm)))
        y_date = max(int(round(h * 0.165)), band_y0 - sm_th - int(round(h * 0.042)))
        d_left = int(round(ox_sm))
        d_right = int(round(ox_sm + 172.0 * s_sm))
        dot_sz = max(3, int(round(12.0 * s_sm)))
        dot_x0 = int(round(ox_sm + 154.0 * s_sm))
        dot_y0 = y_date + sm_th - dot_sz
        date_dot_box = (dot_x0, dot_y0, dot_x0 + dot_sz - 1, dot_y0 + dot_sz - 1)

        top_pad_u = 10.0
        dow_h = max(14, int(round((72.0 + top_pad_u) * s_sm)))
        y_dow = min(int(round(h * 0.84)) - dow_h, band_y1 + int(round(h * 0.042)) - int(round(top_pad_u * s_sm)))

        if hourly_stops:
            bg_frames = [
                _render_backdrop_pill(w, h, s_bg, main_ink, s_band, s_dhi, s_dlo, header_word, cur_year, band_y0, band_y1, date_dot_box, locale_code=lg)
                for s_bg, s_band, s_dhi, s_dlo in hourly_stops
            ]
            layers.append(ImageListLayer(name="hourly_drum", source=DataSource.HOUR, x=0, y=0, frames=bg_frames))
        else:
            bg_im = _render_backdrop_pill(w, h, bg, main_ink, band, dim_hi, dim_lo, header_word, cur_year, band_y0, band_y1, date_dot_box, locale_code=lg)
            layers.append(StaticLayer(name="dial", x=0, y=0, image=bg_im))

        sm_digs = _render_digit_sprites(sm_tw, sm_th, s_sm, _rgba(main_ink), live=True)
        big_digs = _render_digit_sprites(big_tw, big_th, s_big, _rgba(band_ink), live=True)
        dow_frames = _build_dow_frames(w, dow_h, ox_sm, s_sm, main_ink, dow_words, y_offset=top_pad_u, locale_code=lg)

        layers.append(DigitalNumberLayer(name="day", source=DataSource.DAY, x=d_left, y=y_date, digits=sm_digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        layers.append(DigitalNumberLayer(name="month", source=DataSource.MONTH, x=d_right, y=y_date, digits=sm_digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        layers.append(DigitalNumberLayer(name="hour", source=DataSource.HOUR, x=big_x, y=y_hr, digits=big_digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        layers.append(DigitalNumberLayer(name="minute", source=DataSource.MINUTE, x=big_x, y=y_mn, digits=big_digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        layers.append(ImageListLayer(name="weekday", source=DataSource.WEEKDAY, x=0, y=y_dow, frames=dow_frames))
    else:
        if dev.is_round:
            s = min(w, h) / 408.0
        else:
            s = min(w / 320.0, h / 360.0)
        ox = (w - 320.0 * s) * 0.5
        oy = (h - 360.0 * s) * 0.5

        tile_w = max(6, int(round(74.0 * s)))
        tile_h = max(10, int(round(60.0 * s)))
        left_x = int(round(ox))
        right_x = int(round(ox + 172.0 * s))
        y_date = int(round(oy + 56.0 * s))
        y_time = int(round(oy + 150.0 * s))
        top_pad_u = 11.0
        y_dow = int(round(oy + (240.0 - top_pad_u) * s))
        dow_h = max(14, int(round((72.0 + top_pad_u) * s)))

        if hourly_stops:
            bg_frames = [
                _render_backdrop_rect_or_round(w, h, ox, oy, s, s_bg, main_ink, s_band, band_ink, s_dhi, s_dlo, header_word, cur_year, dev.is_round, locale_code=lg)
                for s_bg, s_band, s_dhi, s_dlo in hourly_stops
            ]
            layers.append(ImageListLayer(name="hourly_drum", source=DataSource.HOUR, x=0, y=0, frames=bg_frames))
        else:
            bg_im = _render_backdrop_rect_or_round(w, h, ox, oy, s, bg, main_ink, band, band_ink, dim_hi, dim_lo, header_word, cur_year, dev.is_round, locale_code=lg)
            layers.append(StaticLayer(name="dial", x=0, y=0, image=bg_im))

        main_digs = _render_digit_sprites(tile_w, tile_h, s, _rgba(main_ink), live=True)
        band_digs = _render_digit_sprites(tile_w, tile_h, s, _rgba(band_ink), live=True)
        dow_frames = _build_dow_frames(w, dow_h, ox, s, main_ink, dow_words, y_offset=top_pad_u, locale_code=lg)

        layers.append(DigitalNumberLayer(name="day", source=DataSource.DAY, x=left_x, y=y_date, digits=main_digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        layers.append(DigitalNumberLayer(name="month", source=DataSource.MONTH, x=right_x, y=y_date, digits=main_digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        layers.append(DigitalNumberLayer(name="hour", source=DataSource.HOUR, x=left_x, y=y_time, digits=band_digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        layers.append(DigitalNumberLayer(name="minute", source=DataSource.MINUTE, x=right_x, y=y_time, digits=band_digs, max_digits=2, align=TextAlign.LEFT, zero_pad=True, spacing=0))
        layers.append(ImageListLayer(name="weekday", source=DataSource.WEEKDAY, x=0, y=y_dow, frames=dow_frames))

    ir = KlokFaceIR(
        slug=slug,
        face_id=wf_id,
        title=title,
        lang=lg,
        category=category,
        strap=strap,
        canvas_width=w,
        canvas_height=h,
        corner_radius=dev.corner_radius,
        background_color=_rgba(bg),
        layers=layers,
    )
    ir.mockup_image = render_ir_mockup(ir, target_shape_mask=dev)
    return ir


def _make_static_builder(theme: DrumTheme):
    def _builder(dev: TargetDeviceProfile, lang: str = "en", aod: bool = False) -> KlokFaceIR:
        return _build_drum_ir(
            slug=theme.slug,
            title=theme.title,
            wf_id=theme.wf_id,
            category="Drum Dark" if theme.is_dark else "Drum Daytime",
            strap=theme.strap,
            bg=theme.bg,
            main_ink=theme.main_ink,
            band=theme.band,
            band_ink=theme.band_ink,
            dim_hi=theme.dim_hi,
            dim_lo=theme.dim_lo,
            dev=dev,
            lang=lang,
            aod=aod,
        )

    return _builder


for _slug, _theme in ALL_STATIC_DRUM_THEMES.items():
    register_procedural_adapter(_slug)(_make_static_builder(_theme))


@register_procedural_adapter("drum_hourly_dark")
def build_drum_hourly_dark_native(dev: TargetDeviceProfile, lang: str = "en", aod: bool = False) -> KlokFaceIR:
    stops = [((0, 0, 0), band, C_DIM_HI_DARK, C_DIM_LO_DARK) for band in HOURLY_DARK_BANDS]
    return _build_drum_ir(
        slug="drum_hourly_dark",
        title="Drum Hourly Dark",
        wf_id="88260994",
        category="Drum Dark",
        strap="black",
        bg=(0, 0, 0),
        main_ink=(255, 255, 255),
        band=HOURLY_DARK_BANDS[0],
        band_ink=(0, 0, 0),
        dim_hi=C_DIM_HI_DARK,
        dim_lo=C_DIM_LO_DARK,
        dev=dev,
        lang=lang,
        aod=aod,
        hourly_stops=stops,
    )


@register_procedural_adapter("drum_hourly_light")
def build_drum_hourly_light_native(dev: TargetDeviceProfile, lang: str = "en", aod: bool = False) -> KlokFaceIR:
    main_ink = (34, 42, 46)
    stops = [
        (bg, band, _blend_rgb(bg, main_ink, 0.34), _blend_rgb(bg, main_ink, 0.11))
        for bg, band in HOURLY_LIGHT_STOPS
    ]
    return _build_drum_ir(
        slug="drum_hourly_light",
        title="Drum Hourly Light",
        wf_id="88261014",
        category="Drum Daytime",
        strap="cream",
        bg=HOURLY_LIGHT_STOPS[0][0],
        main_ink=main_ink,
        band=HOURLY_LIGHT_STOPS[0][1],
        band_ink=(255, 255, 255),
        dim_hi=stops[0][2],
        dim_lo=stops[0][3],
        dev=dev,
        lang=lang,
        aod=aod,
        hourly_stops=stops,
    )
