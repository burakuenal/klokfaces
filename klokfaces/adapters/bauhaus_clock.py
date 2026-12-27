"""
Authentic Bauhaus Clock Renderer — Exact 27 Studio Colorways (13 Daytime + 14 Night Lume)
with 3D Sculpted Chrome Hardware & Photorealistic Super-LumiNova OLED Night Mode.

Every RGB value, matte sandblasted ceramic micro-grain, 3D applied chrome baton,
outer 05..60 minute track, tailless concave-flared lancet Hour/Minute hand,
multi-ring machined arbor counterweight Second hand, and pure-black Night Lume glow
is calibrated directly against all 19 uploaded Bauhaus Clock studio references.

EXACT 13 DAYTIME COLORWAYS:
  01. bauhaus_white     — Pure White porcelain dial, charcoal numerals & ticks
  02. bauhaus_mint      — Pale Ice Mint dial, deep petrol-teal numerals & ticks
  03. bauhaus_mist      — Cool Silver-Mist dial, deep slate-navy numerals & ticks
  04. bauhaus_navy      — Midnight Navy dial, pale mint-ice numerals & cyan ticks
  05. bauhaus_green     — Emerald Green dial, vivid lime numerals & mint ticks
  06. bauhaus_cyan      — Cerulean Cyan dial, crisp white numerals & ice-cyan ticks
  07. bauhaus_peach     — Warm Apricot Peach dial, espresso numerals & ticks
  08. bauhaus_yellow    — Golden Bauhaus Yellow dial, dark mahogany numerals & ticks
  09. bauhaus_cream     — Warm Champagne Sand dial, walnut brown numerals & ticks
  10. bauhaus_sage      — Pastel Sage Green dial, deep olive-forest numerals & ticks
  11. bauhaus_lavender  — Pastel Periwinkle Lavender dial, deep indigo numerals & ticks
  12. bauhaus_slate     — Dark Graphite Slate dial (#535458), crisp white numerals & grey ticks
  13. bauhaus_noir      — Matte Obsidian Noir dial (#242527), crisp white numerals & dark-grey ticks

EXACT 14 NIGHT LUME COLORWAYS (Pure #000000 Dial + Stealth Dark-Chrome Hardware):
  14. bauhaus_lume_red       — #DF0E0F Tactical Night-Vision Red Lume
  15. bauhaus_lume_orange    — #FF950E Vivid Amber-Orange Lume
  16. bauhaus_lume_lavender  — #B6AFFF Soft Periwinkle Lavender Lume
  17. bauhaus_lume_pink      — #FFA5C4 Pastel Rose Pink Lume
  18. bauhaus_lume_seafoam   — #95D8C3 Seafoam Mint Lume
  19. bauhaus_lume_sky       — #7CE5FF Bright Sky Blue Lume
  20. bauhaus_lume_cyan      — #0CF4FF Electric Cyan Super-LumiNova
  21. bauhaus_lume_amber     — #FFD9A8 Warm Radium Cream-Amber Lume
  22. bauhaus_lume_green     — #2AFF27 Classic Neon C3 Green Lume
  23. bauhaus_lume_aqua      — #0BFFD1 Vivid Turquoise Aqua Lume
  24. bauhaus_lume_yellow    — #FFEC52 Electric Yellow Lume
  25. bauhaus_lume_lime      — #A1FFB5 Pastel Mint-Lime Lume
  26. bauhaus_lume_ice       — #7EFFFF Glacial Ice Cyan Lume
  27. bauhaus_lume_white     — #FFFFFF Crisp Pure White Lume
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from klokfaces.core.catalog import TargetDeviceProfile
from klokfaces.core.ir import AnalogHandLayer, DataSource, ImageListLayer, KlokFaceIR, Layer, StaticLayer
from klokfaces.core.layout import PROCEDURAL_ADAPTERS, render_ir_mockup

SS = 4  # 4x vector supersampling for razor-sharp chrome bevels & typography


def _scale_rgb(rgb: tuple[int, int, int], factor: float, floor: int = 0) -> tuple[int, int, int]:
    return tuple(max(floor, min(255, int(round(c * factor)))) for c in rgb)


def _hot_core_rgb(rgb: tuple[int, int, int], boost: float = 0.20) -> tuple[int, int, int]:
    return tuple(min(255, int(round(c + (255 - c) * boost))) for c in rgb)


@dataclass(frozen=True)
class BauhausTheme:
    slug: str
    title: str
    preview_name: str
    wf_id: str
    strap: str  # "cream" | "black"
    bg: tuple[int, int, int]
    num: tuple[int, int, int]
    tick: tuple[int, int, int]
    outer_num: tuple[int, int, int]
    lume: tuple[int, int, int]
    grain: float  # matte sandblasted ceramic micro-grain std (RGB units)
    shadow_alpha: int  # soft cast shadow intensity on dial
    summary_tr: str
    summary_en: str
    mode: str = "day"  # "day" | "lume"
    aod_lume: tuple[int, int, int] = (12, 244, 255)


def _make_lume_theme(
    slug: str,
    title: str,
    preview_name: str,
    wf_id: str,
    glow: tuple[int, int, int],
    summary_tr: str,
    summary_en: str,
) -> BauhausTheme:
    dim = _scale_rgb(glow, 0.18, floor=3)
    return BauhausTheme(
        slug=slug,
        title=title,
        preview_name=preview_name,
        wf_id=wf_id,
        strap="black",
        bg=(0, 0, 0),
        num=glow,
        tick=dim,
        outer_num=dim,
        lume=glow,
        grain=0.0,
        shadow_alpha=0,
        summary_tr=summary_tr,
        summary_en=summary_en,
        mode="lume",
        aod_lume=glow,
    )


# EXACT 13 DAYTIME COLORWAYS sampled directly from uploaded studio photographs
BAUHAUS_DAY_THEMES: tuple[BauhausTheme, ...] = (
    BauhausTheme(
        slug="bauhaus_white",
        title="Bauhaus White",
        preview_name="Bauhaus_White",
        wf_id="88260931",
        strap="cream",
        bg=(255, 255, 255),
        num=(46, 47, 48),
        tick=(41, 42, 42),
        outer_num=(46, 47, 48),
        lume=(232, 246, 243),
        grain=0.4,
        shadow_alpha=68,
        summary_tr="Saf beyaz porselen kadran, antrasit Bauhaus rakamlar, 3B krom indeksler ve buz-nane fosforlu krom ibreler.",
        summary_en="Pure white porcelain dial with charcoal Bauhaus numerals, 3D chrome batons, and ice-mint lume hands.",
        mode="day",
        aod_lume=(126, 255, 255),
    ),
    BauhausTheme(
        slug="bauhaus_mint",
        title="Bauhaus Mint",
        preview_name="Bauhaus_Mint",
        wf_id="88260932",
        strap="cream",
        bg=(190, 241, 242),
        num=(31, 76, 89),
        tick=(54, 119, 128),
        outer_num=(48, 108, 118),
        lume=(236, 249, 248),
        grain=2.6,
        shadow_alpha=68,
        summary_tr="Buz nane mat kadran, koyu petrol yeşili Bauhaus tipografisi, 3B krom batonlar ve krom ibreler.",
        summary_en="Matte ice-mint dial with deep petrol-teal Bauhaus numerals, 3D chrome batons, and sculpted silver hands.",
        mode="day",
        aod_lume=(11, 255, 209),
    ),
    BauhausTheme(
        slug="bauhaus_mist",
        title="Bauhaus Mist",
        preview_name="Bauhaus_Mist",
        wf_id="88260933",
        strap="black",
        bg=(182, 197, 205),
        num=(34, 55, 69),
        tick=(58, 88, 108),
        outer_num=(52, 79, 98),
        lume=(239, 248, 245),
        grain=2.8,
        shadow_alpha=72,
        summary_tr="Soğuk gümüş-sis mat kadran, koyu arduvaz laciverti rakamlar ve 3B krom ibreler.",
        summary_en="Cool silver-mist matte dial with deep slate-navy numerals and 3D polished chrome hands.",
        mode="day",
        aod_lume=(124, 229, 255),
    ),
    BauhausTheme(
        slug="bauhaus_navy",
        title="Bauhaus Navy",
        preview_name="Bauhaus_Navy",
        wf_id="88260934",
        strap="black",
        bg=(26, 45, 82),
        num=(222, 253, 242),
        tick=(149, 241, 221),
        outer_num=(165, 244, 227),
        lume=(222, 250, 238),
        grain=2.6,
        shadow_alpha=120,
        summary_tr="Gece laciverti mat kadran, pastel nane-buz rakamlar, turkuaz çizgiler ve 3B krom ibreler.",
        summary_en="Midnight navy matte dial with pale mint-ice numerals, aqua ticks, and 3D chrome hands.",
        mode="day",
        aod_lume=(12, 244, 255),
    ),
    BauhausTheme(
        slug="bauhaus_green",
        title="Bauhaus Green",
        preview_name="Bauhaus_Green",
        wf_id="88260911",
        strap="black",
        bg=(14, 130, 81),
        num=(189, 252, 81),
        tick=(133, 250, 194),
        outer_num=(146, 250, 200),
        lume=(240, 251, 178),
        grain=2.6,
        shadow_alpha=102,
        summary_tr="Zümrüt yeşili mat kadran, parlak limon yeşili Bauhaus rakamlar, nane çizgiler ve sıcak fosforlu krom ibreler.",
        summary_en="Emerald green matte dial with chartreuse-lime numerals, mint ticks, and warm lime-lume chrome hands.",
        mode="day",
        aod_lume=(42, 255, 39),
    ),
    BauhausTheme(
        slug="bauhaus_cyan",
        title="Bauhaus Cyan",
        preview_name="Bauhaus_Cyan",
        wf_id="88260935",
        strap="black",
        bg=(14, 173, 230),
        num=(254, 254, 254),
        tick=(181, 251, 253),
        outer_num=(192, 252, 254),
        lume=(196, 250, 252),
        grain=2.5,
        shadow_alpha=92,
        summary_tr="Canlı gök mavisi (cyan) mat kadran, saf beyaz rakamlar, buz camgöbeği çizgiler ve krom ibreler.",
        summary_en="Vibrant cerulean cyan matte dial with crisp white numerals, ice-cyan ticks, and chrome hands.",
        mode="day",
        aod_lume=(12, 244, 255),
    ),
    BauhausTheme(
        slug="bauhaus_peach",
        title="Bauhaus Peach",
        preview_name="Bauhaus_Peach",
        wf_id="88260936",
        strap="cream",
        bg=(241, 190, 157),
        num=(75, 30, 11),
        tick=(72, 28, 10),
        outer_num=(75, 30, 11),
        lume=(243, 249, 234),
        grain=2.7,
        shadow_alpha=72,
        summary_tr="Sıcak şeftali/kayısı mat kadran, koyu espresso kahve rakamlar ve 3B krom ibreler.",
        summary_en="Warm apricot-peach matte dial with deep espresso numerals and sculpted chrome hands.",
        mode="day",
        aod_lume=(255, 217, 168),
    ),
    BauhausTheme(
        slug="bauhaus_yellow",
        title="Bauhaus Yellow",
        preview_name="Bauhaus_Yellow",
        wf_id="88260937",
        strap="black",
        bg=(255, 205, 14),
        num=(65, 11, 8),
        tick=(103, 48, 12),
        outer_num=(92, 38, 10),
        lume=(236, 248, 228),
        grain=2.4,
        shadow_alpha=82,
        summary_tr="Canlı altın sarısı Bauhaus mat kadran, koyu maun-espresso rakamlar ve 3B krom ibreler.",
        summary_en="Vivid Bauhaus golden-yellow matte dial with dark mahogany numerals and 3D chrome hands.",
        mode="day",
        aod_lume=(255, 236, 82),
    ),
    BauhausTheme(
        slug="bauhaus_cream",
        title="Bauhaus Cream",
        preview_name="Bauhaus_Cream",
        wf_id="88260913",
        strap="cream",
        bg=(237, 218, 170),
        num=(74, 54, 25),
        tick=(126, 103, 69),
        outer_num=(116, 92, 60),
        lume=(235, 246, 242),
        grain=2.7,
        shadow_alpha=70,
        summary_tr="Sıcak şampanya kum-krem mat kadran, ceviz kahvesi rakamlar ve 3B krom ibreler.",
        summary_en="Warm champagne-sand matte dial with walnut-brown numerals and 3D chrome hands.",
        mode="day",
        aod_lume=(255, 217, 168),
    ),
    BauhausTheme(
        slug="bauhaus_sage",
        title="Bauhaus Sage",
        preview_name="Bauhaus_Sage",
        wf_id="88260938",
        strap="cream",
        bg=(196, 210, 177),
        num=(41, 58, 25),
        tick=(59, 76, 48),
        outer_num=(52, 70, 40),
        lume=(234, 246, 240),
        grain=2.8,
        shadow_alpha=72,
        summary_tr="Pastel adaçayı yeşili mat kadran, koyu zeytin-orman yeşili rakamlar ve 3B krom ibreler.",
        summary_en="Pastel sage-green matte dial with deep olive-forest numerals and 3D chrome hands.",
        mode="day",
        aod_lume=(161, 255, 181),
    ),
    BauhausTheme(
        slug="bauhaus_lavender",
        title="Bauhaus Lavender",
        preview_name="Bauhaus_Lavender",
        wf_id="88260939",
        strap="cream",
        bg=(208, 213, 242),
        num=(56, 65, 115),
        tick=(104, 111, 159),
        outer_num=(92, 99, 148),
        lume=(238, 246, 248),
        grain=2.7,
        shadow_alpha=72,
        summary_tr="Pastel lavanta-periwinkle mat kadran, koyu çivit laciverti rakamlar ve 3B krom ibreler.",
        summary_en="Pastel periwinkle-lavender matte dial with deep indigo numerals and 3D chrome hands.",
        mode="day",
        aod_lume=(182, 175, 255),
    ),
    BauhausTheme(
        slug="bauhaus_slate",
        title="Bauhaus Slate",
        preview_name="Bauhaus_Slate",
        wf_id="88260940",
        strap="black",
        bg=(83, 84, 88),
        num=(248, 250, 252),
        tick=(123, 124, 128),
        outer_num=(123, 124, 128),
        lume=(238, 244, 249),
        grain=3.2,
        shadow_alpha=125,
        summary_tr="Koyu grafit-arduvaz mat seramik kadran, saf beyaz Bauhaus rakamlar, gri çizgiler ve 3B krom ibreler.",
        summary_en="Dark graphite slate matte dial with crisp pure-white numerals, subtle grey ticks, and 3D chrome hands.",
        mode="day",
        aod_lume=(255, 255, 255),
    ),
    BauhausTheme(
        slug="bauhaus_noir",
        title="Bauhaus Noir",
        preview_name="Bauhaus_Noir",
        wf_id="88260941",
        strap="black",
        bg=(36, 37, 39),
        num=(248, 248, 250),
        tick=(86, 86, 90),
        outer_num=(86, 86, 90),
        lume=(240, 245, 250),
        grain=2.8,
        shadow_alpha=145,
        summary_tr="Mat siyah (Noir) obsidyen kadran, parlak beyaz Bauhaus rakamlar, koyu gri çizgiler ve 3B krom ibreler.",
        summary_en="Matte obsidian Noir dial with crisp white Bauhaus numerals, understated dark-grey ticks, and 3D chrome hands.",
        mode="day",
        aod_lume=(255, 255, 255),
    ),
)

# EXACT 14 NIGHT LUME COLORWAYS sampled directly from the 14-dot lume palette & macro night shots
BAUHAUS_LUME_THEMES: tuple[BauhausTheme, ...] = (
    _make_lume_theme(
        "bauhaus_lume_red", "Bauhaus Lume Red", "Bauhaus_Lume_Red", "88260942", (223, 14, 15),
        "Gece görüş kırmızısı (Night Lume) fosforlu siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with tactical night-vision red Super-LumiNova and stealth dark-chrome hands.",
    ),
    _make_lume_theme(
        "bauhaus_lume_orange", "Bauhaus Lume Orange", "Bauhaus_Lume_Orange", "88260943", (255, 149, 14),
        "Parlak turuncu (Night Lume) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with vivid amber-orange Super-LumiNova and stealth dark-chrome hands.",
    ),
    _make_lume_theme(
        "bauhaus_lume_lavender", "Bauhaus Lume Lavender", "Bauhaus_Lume_Lavender", "88260944", (182, 175, 255),
        "Lavanta moru (Night Lume) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with soft periwinkle-lavender Super-LumiNova and stealth dark-chrome hands.",
    ),
    _make_lume_theme(
        "bauhaus_lume_pink", "Bauhaus Lume Pink", "Bauhaus_Lume_Pink", "88260945", (255, 165, 196),
        "Pastel gül pembesi (Night Lume) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with pastel rose-pink Super-LumiNova and stealth dark-chrome hands.",
    ),
    _make_lume_theme(
        "bauhaus_lume_seafoam", "Bauhaus Lume Seafoam", "Bauhaus_Lume_Seafoam", "88260946", (149, 216, 195),
        "Deniz köpüğü nane (Night Lume) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with seafoam-mint Super-LumiNova and stealth dark-chrome hands.",
    ),
    _make_lume_theme(
        "bauhaus_lume_sky", "Bauhaus Lume Sky", "Bauhaus_Lume_Sky", "88260947", (124, 229, 255),
        "Gök mavisi (Night Lume) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with bright sky-blue Super-LumiNova and stealth dark-chrome hands.",
    ),
    _make_lume_theme(
        "bauhaus_lume_cyan", "Bauhaus Lume Cyan", "Bauhaus_Lume_Cyan", "88260948", (12, 244, 255),
        "Elektrik camgöbeği (Night Lume) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with electric cyan Super-LumiNova and stealth dark-chrome hands.",
    ),
    _make_lume_theme(
        "bauhaus_lume_amber", "Bauhaus Lume Amber", "Bauhaus_Lume_Amber", "88260949", (255, 217, 168),
        "Sıcak radyum-amber krem (Night Lume) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with warm radium cream-amber Super-LumiNova and stealth dark-chrome hands.",
    ),
    _make_lume_theme(
        "bauhaus_lume_green", "Bauhaus Lume Green", "Bauhaus_Lume_Green", "88260950", (42, 255, 39),
        "Klasik neon C3 yeşil (Night Lume) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with classic neon C3 green Super-LumiNova and stealth dark-chrome hands.",
    ),
    _make_lume_theme(
        "bauhaus_lume_aqua", "Bauhaus Lume Aqua", "Bauhaus_Lume_Aqua", "88260951", (11, 255, 209),
        "Canlı turkuaz (Night Lume) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with vivid turquoise-aqua Super-LumiNova and stealth dark-chrome hands.",
    ),
    _make_lume_theme(
        "bauhaus_lume_yellow", "Bauhaus Lume Yellow", "Bauhaus_Lume_Yellow", "88260952", (255, 236, 82),
        "Elektrik sarısı (Night Lume) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with electric yellow Super-LumiNova and stealth dark-chrome hands.",
    ),
    _make_lume_theme(
        "bauhaus_lume_lime", "Bauhaus Lume Lime", "Bauhaus_Lume_Lime", "88260953", (161, 255, 181),
        "Pastel limon-nane (Night Lume) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with pastel mint-lime Super-LumiNova and stealth dark-chrome hands.",
    ),
    _make_lume_theme(
        "bauhaus_lume_ice", "Bauhaus Lume Ice", "Bauhaus_Lume_Ice", "88260954", (126, 255, 255),
        "Buzul camgöbeği (Night Lume) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with glacial ice-cyan Super-LumiNova and stealth dark-chrome hands.",
    ),
    _make_lume_theme(
        "bauhaus_lume_white", "Bauhaus Lume White", "Bauhaus_Lume_White", "88260955", (255, 255, 255),
        "Saf parlak beyaz (Night Lume) fosforlu siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with crisp pure-white Super-LumiNova and stealth dark-chrome hands.",
    ),
)

BAUHAUS_THEMES: tuple[BauhausTheme, ...] = BAUHAUS_DAY_THEMES + BAUHAUS_LUME_THEMES
BAUHAUS_BY_SLUG: dict[str, BauhausTheme] = {t.slug: t for t in BAUHAUS_THEMES}


# ---------------------------------------------------------------------------
# Geometry & Bauhaus Monoline Numeral Typography (Vector Strokes at 4x SS)
# ---------------------------------------------------------------------------
def _even(n: int) -> int:
    return max(2, n if n % 2 == 0 else n + 1)


def ray_hit_rrect(hw: float, hh: float, r: float, deg: float) -> float:
    a = math.radians(deg)
    dx, dy = math.sin(a), -math.cos(a)
    tx = hw / abs(dx) if abs(dx) > 1e-9 else 1e9
    ty = hh / abs(dy) if abs(dy) > 1e-9 else 1e9
    t = min(tx, ty)
    px, py = dx * t, dy * t
    ix, iy = hw - r, hh - r
    if abs(px) > ix and abs(py) > iy:
        ccx, ccy = math.copysign(ix, px), math.copysign(iy, py)
        b = -(dx * ccx + dy * ccy)
        c = ccx * ccx + ccy * ccy - r * r
        t = -b + math.sqrt(max(0.0, b * b - c))
    return t


def _perimeter_hit(w: int, h: int, shape: str, corner_radius: int, inset: float, deg: float) -> float:
    if shape == "round":
        return (min(w, h) / 2.0 - inset) * SS
    hw = (w / 2.0 - inset) * SS
    hh = (h / 2.0 - inset) * SS
    r = max(4.0, min(corner_radius, min(w, h) / 2.0) - inset) * SS
    return ray_hit_rrect(hw, hh, r, deg)


def _draw_stroke(dr: ImageDraw.ImageDraw, pts: list[tuple[float, float]], width: float) -> None:
    r = width / 2.0
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        if ln > 1e-6:
            nx, ny = -dy / ln * r, dx / ln * r
            dr.polygon(
                [(x0 - nx, y0 - ny), (x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny)],
                fill=255,
            )
        dr.ellipse([x0 - r, y0 - r, x0 + r, y0 + r], fill=255)
    if pts:
        xe, ye = pts[-1]
        dr.ellipse([xe - r, ye - r, xe + r, ye + r], fill=255)


def _arc_pts(
    cx: float, cy: float, rx: float, ry: float, a0_deg: float, a1_deg: float, steps: int = 44
) -> list[tuple[float, float]]:
    return [
        (
            cx + rx * math.cos(math.radians(a0_deg + (a1_deg - a0_deg) * i / steps)),
            cy + ry * math.sin(math.radians(a0_deg + (a1_deg - a0_deg) * i / steps)),
        )
        for i in range(steps + 1)
    ]


def _bauhaus_glyph_mask(ch: str, h_ss: float, stroke_ratio: float = 0.145) -> Image.Image:
    """Authentic wide geometric monoline rounded-cap Bauhaus Clock glyph (0..9)."""
    st = h_ss * stroke_ratio
    r = st / 2.0
    if ch == "1":
        gw = st * 1.15
    elif ch == "7":
        gw = h_ss * 1.02
    else:
        gw = h_ss * 1.12

    pad = int(math.ceil(st * 0.65)) + 2
    wi = int(math.ceil(gw)) + pad * 2
    hi = int(math.ceil(h_ss)) + pad * 2
    im = Image.new("L", (wi, hi), 0)
    dr = ImageDraw.Draw(im)

    xL = pad + r
    xR = pad + gw - r
    xM = (xL + xR) / 2.0
    yT = pad + r
    yB = pad + h_ss - r
    yM = (yT + yB) / 2.0
    uw = xR - xL
    uh = yB - yT

    if ch == "1":
        _draw_stroke(dr, [(xM, yT), (xM, yB)], st)
    elif ch == "0":
        _draw_stroke(dr, _arc_pts(xM, yM, uw / 2.0, uh / 2.0, 0, 360, 64), st)
    elif ch == "2":
        ry_top = uh * 0.285
        arc = _arc_pts(xM + uw * 0.02, yT + ry_top, uw * 0.48, ry_top, 198, 360 + 28, 40)
        p_end = arc[-1]
        diag = [
            (
                (1 - t) ** 2 * p_end[0] + 2 * (1 - t) * t * (xL + uw * 0.44) + t**2 * xL,
                (1 - t) ** 2 * p_end[1] + 2 * (1 - t) * t * (yT + uh * 0.72) + t**2 * yB,
            )
            for t in (i / 16.0 for i in range(1, 17))
        ]
        _draw_stroke(dr, arc + diag + [(xR, yB)], st)
    elif ch == "3":
        top_ry = uh * 0.24
        bot_ry = uh * 0.27
        waist_y = yT + top_ry * 2.0
        top_arc = _arc_pts(xM + uw * 0.02, yT + top_ry, uw * 0.45, top_ry, 202, 360 + 90, 36)
        bot_arc = _arc_pts(xM + uw * 0.02, yB - bot_ry, uw * 0.48, bot_ry, 270, 360 + 160, 40)
        _draw_stroke(dr, top_arc + [(xM - uw * 0.12, waist_y)], st)
        _draw_stroke(dr, bot_arc, st)
    elif ch == "4":
        stem_x = xL + uw * 0.72
        bar_y = yT + uh * 0.68
        _draw_stroke(dr, [(stem_x, yT), (xL, bar_y), (xR, bar_y)], st)
        _draw_stroke(dr, [(stem_x, yT), (stem_x, yB)], st)
    elif ch == "5":
        drop_y = yT + uh * 0.44
        bot_ry = uh * 0.305
        _draw_stroke(dr, [(xR - uw * 0.06, yT), (xL + uw * 0.06, yT), (xL + uw * 0.04, drop_y)], st)
        bowl = _arc_pts(xM + uw * 0.02, yB - bot_ry, uw * 0.48, bot_ry, 222, 360 + 158, 44)
        _draw_stroke(dr, [(xL + uw * 0.04, drop_y)] + bowl, st)
    elif ch == "6":
        bot_ry = uh * 0.30
        _draw_stroke(dr, _arc_pts(xM, yB - bot_ry, uw * 0.49, bot_ry, 0, 360, 52), st)
        _draw_stroke(dr, _arc_pts(xM + uw * 0.12, yT + uh * 0.56, uw * 0.61, uh * 0.56, 178, 286, 30), st)
    elif ch == "7":
        _draw_stroke(dr, [(xL, yT), (xR, yT), (xL + uw * 0.28, yB)], st)
    elif ch == "8":
        top_ry = uh * 0.23
        bot_ry = uh * 0.27
        _draw_stroke(dr, _arc_pts(xM, yT + top_ry, uw * 0.44, top_ry, 0, 360, 48), st)
        _draw_stroke(dr, _arc_pts(xM, yB - bot_ry, uw * 0.50, bot_ry, 0, 360, 48), st)
    elif ch == "9":
        return _bauhaus_glyph_mask("6", h_ss, stroke_ratio).rotate(180)
    return im


def bauhaus_number_mask(
    text: str, h_px: float, stroke_ratio: float = 0.145, track_ratio: float = 0.22
) -> Image.Image:
    h_ss = h_px * SS
    masks = []
    for ch in text:
        m = _bauhaus_glyph_mask(ch, h_ss, stroke_ratio)
        bb = m.getbbox()
        masks.append(m.crop((bb[0], 0, bb[2], m.height)) if bb else m)
    gap = int(round(h_ss * track_ratio))
    tw = sum(m.width for m in masks) + gap * max(0, len(masks) - 1)
    th = max(m.height for m in masks)
    out = Image.new("L", (tw, th), 0)
    x = 0
    for m in masks:
        out.paste(m, (x, (th - m.height) // 2))
        x += m.width + gap
    return out


def _paste_colored_mask(canvas: Image.Image, mask: Image.Image, cx: float, cy: float, rgba: tuple[int, int, int, int]) -> None:
    solid = Image.new("RGBA", mask.size, rgba)
    canvas.paste(solid, (int(round(cx - mask.width / 2.0)), int(round(cy - mask.height / 2.0))), mask)


def _paste_luminous_mask(
    canvas: Image.Image,
    mask: Image.Image,
    cx: float,
    cy: float,
    glow_rgb: tuple[int, int, int],
    blur_ss: float,
    halo_strength: float = 0.34,
) -> None:
    """Stamp a phosphorescent Super-LumiNova numeral with subtle aura + bright hot inner spine."""
    pad = max(8, int(math.ceil(blur_ss * 3.2)))
    pw, ph = mask.width + pad * 2, mask.height + pad * 2
    padded = Image.new("L", (pw, ph), 0)
    padded.paste(mask, (pad, pad))

    # 1. Soft atmospheric Super-LumiNova bloom behind numeral
    halo_a = padded.filter(ImageFilter.GaussianBlur(max(1.0, blur_ss))).point(
        lambda v: min(255, int(v * halo_strength))
    )
    halo_im = Image.new("RGBA", (pw, ph), (*glow_rgb, 255))
    halo_im.putalpha(halo_a)
    px = int(round(cx - pw / 2.0))
    py = int(round(cy - ph / 2.0))
    canvas.alpha_composite(halo_im, (px, py))

    # 2. Tight bright inner bloom + crisp glowing core matching baton/hand radiance
    tight_a = padded.filter(ImageFilter.GaussianBlur(max(0.8, blur_ss * 0.36))).point(
        lambda v: min(255, int(v * min(0.65, halo_strength * 1.45)))
    )
    tight_im = Image.new("RGBA", (pw, ph), (*glow_rgb, 255))
    tight_im.putalpha(tight_a)
    canvas.alpha_composite(tight_im, (px, py))

    core_im = Image.new("RGBA", mask.size, (*glow_rgb, 255))
    canvas.paste(core_im, (int(round(cx - mask.width / 2.0)), int(round(cy - mask.height / 2.0))), mask)

    # 3. Radiant hot center ridge matching '2' and '3' in Night Lume macro refs
    inner_m = mask.filter(ImageFilter.MinFilter(3))
    hot = _hot_core_rgb(glow_rgb, boost=0.24)
    hot_im = Image.new("RGBA", mask.size, (*hot, 230))
    canvas.paste(hot_im, (int(round(cx - mask.width / 2.0)), int(round(cy - mask.height / 2.0))), inner_m)


# ---------------------------------------------------------------------------
# 3D Applied Polished-Chrome Baton Sprite (Matched to Macro Refs 4 & 5!)
# ---------------------------------------------------------------------------
def _make_3d_chrome_baton_sprite(
    length_ss: float, half_w_ss: float, lume_rgb: tuple[int, int, int], shadow_alpha: int
) -> Image.Image:
    """
    Build a horizontal (east-west) 3D applied polished-chrome baton sprite at 4x SS
    with soft directional drop shadow, metallic silver specular bevel, dark recessed
    channel rim, and plump Super-LumiNova core (matching Macro Images 4 & 5).
    """
    pad = int(math.ceil(half_w_ss * 3.0))
    bw = int(math.ceil(length_ss)) + pad * 2
    bh = int(math.ceil(half_w_ss * 2.0)) + pad * 2
    cy = bh / 2.0
    x0 = float(pad)
    x1 = x0 + length_ss

    def capsule_mask(rx0: float, rx1: float, hr: float) -> Image.Image:
        m = Image.new("L", (bw, bh), 0)
        d = ImageDraw.Draw(m)
        d.rounded_rectangle([rx0, cy - hr, rx1, cy + hr], radius=hr, fill=255)
        return m

    # Base transparent sprite
    sprite = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))

    # 1. Outer metallic bevel body (vertical chrome light gradient: bright white-silver top -> cool steel bottom)
    outer_m = capsule_mask(x0, x1, half_w_ss)
    y_coords = np.linspace(0.0, 1.0, bh, dtype=np.float32)[:, None]
    # Normalize across capsule vertical extent [cy - half_w, cy + half_w]
    v = np.clip((np.arange(bh, dtype=np.float32)[:, None] - (cy - half_w_ss)) / max(1.0, 2.0 * half_w_ss), 0.0, 1.0)
    # Metallic silver profile: crisp highlight top -> bright silver middle -> darker chrome bottom reflection -> faint bottom bounce
    luma_prof = np.where(
        v < 0.25,
        248.0 - 20.0 * (v / 0.25),
        np.where(
            v < 0.65,
            228.0 - 52.0 * ((v - 0.25) / 0.40),
            np.where(v < 0.88, 176.0 - 44.0 * ((v - 0.65) / 0.23), 132.0 + 48.0 * ((v - 0.88) / 0.12)),
        ),
    )
    chrome_arr = np.zeros((bh, bw, 4), dtype=np.uint8)
    chrome_arr[:, :, 0] = np.clip(luma_prof - 3.0, 0, 255).astype(np.uint8)
    chrome_arr[:, :, 1] = np.clip(luma_prof, 0, 255).astype(np.uint8)
    chrome_arr[:, :, 2] = np.clip(luma_prof + 5.0, 0, 255).astype(np.uint8)
    chrome_arr[:, :, 3] = np.asarray(outer_m)
    sprite.alpha_composite(Image.fromarray(chrome_arr, mode="RGBA"))

    # Crisp thin outer chrome rim contour so baton reads cleanly even on pure #FFFFFF white
    rim_img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    ImageDraw.Draw(rim_img).rounded_rectangle(
        [x0, cy - half_w_ss, x1, cy + half_w_ss],
        radius=half_w_ss,
        outline=(128, 136, 144, 215),
        width=max(1, int(round(half_w_ss * 0.14))),
    )
    sprite.alpha_composite(rim_img)

    # Top specular ridge highlight on the chrome housing
    hi_inset = half_w_ss * 0.22
    hi_m = capsule_mask(x0 + hi_inset, x1 - hi_inset, max(1.0, half_w_ss * 0.78))
    hi_layer = Image.new("RGBA", (bw, bh), (252, 254, 255, 160))
    sprite.paste(hi_layer, (0, 0), hi_m)

    # 2. Recessed dark metallic channel wall (exact groove visible in Macro Image 5!)
    wall_in_x = half_w_ss * 0.50
    wall_r = max(1.5, half_w_ss * 0.56)
    wall_m = capsule_mask(x0 + wall_in_x, x1 - wall_in_x, wall_r)
    sprite.paste(Image.new("RGBA", (bw, bh), (118, 128, 136, 255)), (0, 0), wall_m)

    # Bottom inner lip catchlight inside groove
    lip_m = capsule_mask(x0 + wall_in_x + half_w_ss * 0.06, x1 - wall_in_x - half_w_ss * 0.06, max(1.0, wall_r * 0.88))
    sprite.paste(Image.new("RGBA", (bw, bh), (242, 248, 250, 255)), (0, int(round(half_w_ss * 0.08))), lip_m)

    # 3. Pillowy Super-LumiNova luminous core inside recessed well
    lume_in_x = half_w_ss * 0.62
    lume_r = max(1.2, half_w_ss * 0.44)
    lume_m = capsule_mask(x0 + lume_in_x, x1 - lume_in_x, lume_r)
    lr, lg, lb = lume_rgb
    lv = np.clip((np.arange(bh, dtype=np.float32)[:, None] - (cy - lume_r)) / max(1.0, 2.0 * lume_r), 0.0, 1.0)
    # Subtle soft shading along top edge of pillowy lume core
    shade = 0.89 + 0.11 * np.sin(lv * math.pi * 0.75)
    lume_arr = np.zeros((bh, bw, 4), dtype=np.uint8)
    lume_arr[:, :, 0] = np.clip(lr * shade, 0, 255).astype(np.uint8)
    lume_arr[:, :, 1] = np.clip(lg * shade, 0, 255).astype(np.uint8)
    lume_arr[:, :, 2] = np.clip(lb * shade, 0, 255).astype(np.uint8)
    lume_arr[:, :, 3] = np.asarray(lume_m)
    sprite.alpha_composite(Image.fromarray(lume_arr, mode="RGBA"))

    return sprite


def _paste_3d_baton_radial(
    canvas: Image.Image,
    cx_ss: float,
    cy_ss: float,
    deg: float,
    t_out: float,
    baton_len_ss: float,
    half_w_ss: float,
    lume_rgb: tuple[int, int, int],
    shadow_alpha: int,
) -> None:
    """Stamp a rotated 3D applied chrome baton with realistic downward-cast drop shadow."""
    rad = math.radians(deg)
    dx, dy = math.sin(rad), -math.cos(rad)
    t_mid = t_out - baton_len_ss / 2.0
    mx = cx_ss + dx * t_mid
    my = cy_ss + dy * t_mid

    # Horizontal baton sprite rotated so its long axis aligns radially along (dx, dy)
    # PIL rotate is CCW; radial angle from +X (east) in screen coords is atan2(dy, dx), so rotate by -atan2_deg
    rot_ccw = -math.degrees(math.atan2(dy, dx))
    base_sprite = _make_3d_chrome_baton_sprite(baton_len_ss, half_w_ss, lume_rgb, shadow_alpha)

    # First cast a consistent downward-lit studio drop shadow (in screen space!)
    sh_alpha = base_sprite.split()[3].rotate(rot_ccw, resample=Image.Resampling.BICUBIC, expand=True)
    sh_pad = int(math.ceil(half_w_ss * 2.2))
    sh_canvas = Image.new("L", (sh_alpha.width + sh_pad * 2, sh_alpha.height + sh_pad * 2), 0)
    sh_canvas.paste(sh_alpha, (sh_pad, sh_pad))
    sh_blur = sh_canvas.filter(ImageFilter.GaussianBlur(max(1.0, half_w_ss * 0.58))).point(
        lambda v: int(v * (shadow_alpha / 255.0))
    )
    sh_rgba = Image.new("RGBA", sh_blur.size, (12, 18, 26, 255))
    sh_rgba.putalpha(sh_blur)
    sh_x = int(round(mx - sh_rgba.width / 2.0 + half_w_ss * 0.12))
    sh_y = int(round(my - sh_rgba.height / 2.0 + half_w_ss * 0.58))
    canvas.alpha_composite(sh_rgba, (sh_x, sh_y))

    # Composite rotated 3D chrome baton on top
    rot_sprite = base_sprite.rotate(rot_ccw, resample=Image.Resampling.BICUBIC, expand=True)
    bx = int(round(mx - rot_sprite.width / 2.0))
    by = int(round(my - rot_sprite.height / 2.0))
    canvas.alpha_composite(rot_sprite, (bx, by))


def _make_lume_baton_sprite(
    length_ss: float,
    half_w_ss: float,
    glow_rgb: tuple[int, int, int],
    halo_strength: float = 0.34,
) -> Image.Image:
    """
    Build a horizontal (east-west) Night Lume 3D stealth dark-chrome baton sprite at 4x SS
    (matching Cyan & Warm Amber night macro shots):
      - Subtle dark obsidian-gunmetal metal frame catching faint ambient bevel sheen
      - Soft phosphorescent aura halo around the luminous pill
      - Blazing glowing Super-LumiNova pill core with hot luminous center ridge
    """
    pad = int(math.ceil(half_w_ss * 3.8))
    bw = int(math.ceil(length_ss)) + pad * 2
    bh = int(math.ceil(half_w_ss * 2.0)) + pad * 2
    cy = bh / 2.0
    x0 = float(pad)
    x1 = x0 + length_ss

    def capsule_mask(rx0: float, rx1: float, hr: float) -> Image.Image:
        m = Image.new("L", (bw, bh), 0)
        ImageDraw.Draw(m).rounded_rectangle([rx0, cy - hr, rx1, cy + hr], radius=hr, fill=255)
        return m

    sprite = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))

    # 1. Soft phosphorescent glow halo radiating behind & across dark metal bezel
    lume_in_x = half_w_ss * 0.56
    lume_r = max(1.3, half_w_ss * 0.46)
    lume_m = capsule_mask(x0 + lume_in_x, x1 - lume_in_x, lume_r)

    halo_a = lume_m.filter(ImageFilter.GaussianBlur(max(1.2, half_w_ss * 1.15))).point(
        lambda v: min(255, int(v * halo_strength))
    )
    halo_im = Image.new("RGBA", (bw, bh), (*glow_rgb, 255))
    halo_im.putalpha(halo_a)
    sprite.alpha_composite(halo_im)

    # 2. Stealth dark-chrome / obsidian metallic baton frame (visible silhouette around glowing pill!)
    outer_m = capsule_mask(x0, x1, half_w_ss)
    v = np.clip((np.arange(bh, dtype=np.float32)[:, None] - (cy - half_w_ss)) / max(1.0, 2.0 * half_w_ss), 0.0, 1.0)
    dark_luma = np.where(v < 0.30, 32.0 - 14.0 * (v / 0.30), 18.0 - 10.0 * ((v - 0.30) / 0.70))
    frame_arr = np.zeros((bh, bw, 4), dtype=np.uint8)
    frame_arr[:, :, 0] = np.clip(dark_luma, 0, 255).astype(np.uint8)
    frame_arr[:, :, 1] = np.clip(dark_luma + 2.0, 0, 255).astype(np.uint8)
    frame_arr[:, :, 2] = np.clip(dark_luma + 4.0, 0, 255).astype(np.uint8)
    frame_arr[:, :, 3] = np.asarray(outer_m)
    sprite.alpha_composite(Image.fromarray(frame_arr, mode="RGBA"))

    # Subtle specular rim outline on dark metal housing
    rim_im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    rim_tint = (
        min(52, 22 + glow_rgb[0] // 14),
        min(56, 24 + glow_rgb[1] // 14),
        min(60, 26 + glow_rgb[2] // 14),
        210,
    )
    ImageDraw.Draw(rim_im).rounded_rectangle(
        [x0, cy - half_w_ss, x1, cy + half_w_ss],
        radius=half_w_ss,
        outline=rim_tint,
        width=max(1, int(round(half_w_ss * 0.13))),
    )
    sprite.alpha_composite(rim_im)

    # Dark recessed channel seat immediately around glowing pill
    wall_m = capsule_mask(x0 + half_w_ss * 0.48, x1 - half_w_ss * 0.48, max(1.4, half_w_ss * 0.56))
    sprite.paste(Image.new("RGBA", (bw, bh), (5, 7, 9, 255)), (0, 0), wall_m)

    # 3. Tight inner glow bleed over the dark channel lip
    tight_a = lume_m.filter(ImageFilter.GaussianBlur(max(0.8, half_w_ss * 0.42))).point(
        lambda v: min(255, int(v * min(0.75, halo_strength * 1.65)))
    )
    tight_im = Image.new("RGBA", (bw, bh), (*glow_rgb, 255))
    tight_im.putalpha(tight_a)
    sprite.alpha_composite(tight_im)

    # 4. Blazing Super-LumiNova pill core with hot luminous center
    lv = np.clip((np.arange(bh, dtype=np.float32)[:, None] - (cy - lume_r)) / max(1.0, 2.0 * lume_r), 0.0, 1.0)
    center_boost = np.maximum(0.0, np.sin(lv * math.pi)) ** 1.6  # 0 at pill edge -> 1 along center axis
    lr, lg, lb = glow_rgb
    hr, hg, hb = _hot_core_rgb(glow_rgb, boost=0.28)
    pill_arr = np.zeros((bh, bw, 4), dtype=np.uint8)
    pill_arr[:, :, 0] = np.clip(lr + (hr - lr) * center_boost, 0, 255).astype(np.uint8)
    pill_arr[:, :, 1] = np.clip(lg + (hg - lg) * center_boost, 0, 255).astype(np.uint8)
    pill_arr[:, :, 2] = np.clip(lb + (hb - lb) * center_boost, 0, 255).astype(np.uint8)
    pill_arr[:, :, 3] = np.asarray(lume_m)
    sprite.alpha_composite(Image.fromarray(pill_arr, mode="RGBA"))
    return sprite


def _rrect_point_and_normal(hw: float, hh: float, r: float, frac: float) -> tuple[float, float, float, float]:
    """
    Analytic uniform arc-length parameterization of a rounded rectangle centered at (0, 0),
    starting clockwise from top-center (12 o'clock, frac=0.0).
    Returns `(px, py, out_nx, out_ny)` in the same coordinate units as `hw, hh, r`.
    """
    r = max(1.0, min(r, hw - 1.0, hh - 1.0))
    sh = max(0.0, hw - r)  # half straight horizontal
    sv = max(0.0, hh - r)  # half straight vertical
    arc = 0.5 * math.pi * r
    L = 4.0 * sh + 4.0 * sv + 4.0 * arc
    s = (frac % 1.0) * L

    # 1. Top-right straight: (0, -hh) -> (sh, -hh)
    if s < sh:
        return s, -hh, 0.0, -1.0
    s -= sh
    # 2. Top-right quarter arc: angle -pi/2 -> 0
    if s < arc:
        a = -0.5 * math.pi + (s / arc) * (0.5 * math.pi)
        return sh + r * math.cos(a), -sv + r * math.sin(a), math.cos(a), math.sin(a)
    s -= arc
    # 3. Right straight: (hw, -sv) -> (hw, sv)
    if s < 2.0 * sv:
        return hw, -sv + s, 1.0, 0.0
    s -= 2.0 * sv
    # 4. Bottom-right quarter arc: angle 0 -> pi/2
    if s < arc:
        a = (s / arc) * (0.5 * math.pi)
        return sh + r * math.cos(a), sv + r * math.sin(a), math.cos(a), math.sin(a)
    s -= arc
    # 5. Bottom straight: (sh, hh) -> (-sh, hh)
    if s < 2.0 * sh:
        return sh - s, hh, 0.0, 1.0
    s -= 2.0 * sh
    # 6. Bottom-left quarter arc: angle pi/2 -> pi
    if s < arc:
        a = 0.5 * math.pi + (s / arc) * (0.5 * math.pi)
        return -sh + r * math.cos(a), sv + r * math.sin(a), math.cos(a), math.sin(a)
    s -= arc
    # 7. Left straight: (-hw, sv) -> (-hw, -sv)
    if s < 2.0 * sv:
        return -hw, sv - s, -1.0, 0.0
    s -= 2.0 * sv
    # 8. Top-left quarter arc: angle pi -> 3pi/2
    if s < arc:
        a = math.pi + (s / arc) * (0.5 * math.pi)
        return -sh + r * math.cos(a), -sv + r * math.sin(a), math.cos(a), math.sin(a)
    s -= arc
    # 9. Top-left straight: (-sh, -hh) -> (0, -hh)
    return -sh + s, -hh, 0.0, -1.0


def _track_anchor(
    w: int,
    h: int,
    shape: str,
    corner_radius: int,
    inset: float,
    frac: float,
) -> tuple[float, float, float, float, float, float]:
    """
    Compute `(px_ss, py_ss, dx, dy, onx, ony)` relative to dial center `(cx, cy)` for
    perimeter position `frac ∈ [0, 1)` (0 = 12 o'clock, 0.25 = 3 o'clock):
      - Round: exact polar circle (`on == d == radial`).
      - Rect: exact uniform arc-length rounded-rectangle perimeter so all 60 ticks &
        all 4 corners are evenly balanced, with smooth horological inward direction `d`.
      - Pill: polar ray-cast onto pill capsule.
    """
    if shape == "round":
        deg = frac * 360.0
        rad = math.radians(deg)
        dx, dy = math.sin(rad), -math.cos(rad)
        t = (min(w, h) / 2.0 - inset) * SS
        return dx * t, dy * t, dx, dy, dx, dy

    if shape == "rect":
        hw = (w / 2.0 - inset) * SS
        hh = (h / 2.0 - inset) * SS
        # Keep a generous smooth corner arc inside the outer bezel so corners wrap evenly
        r_raw = max(4.0, min(corner_radius, min(w, h) / 2.0) - inset) * SS
        px, py, onx, ony = _rrect_point_and_normal(hw, hh, r_raw, frac)
        dist = math.hypot(px, py) or 1.0
        rx, ry = px / dist, py / dist
        # Smooth horological blend (62% curve outward normal + 38% center-radial)
        bx = 0.62 * onx + 0.38 * rx
        by = 0.62 * ony + 0.38 * ry
        bl = math.hypot(bx, by) or 1.0
        return px, py, bx / bl, by / bl, onx, ony

    # Pill displays
    deg = frac * 360.0
    rad = math.radians(deg)
    dx, dy = math.sin(rad), -math.cos(rad)
    t = _perimeter_hit(w, h, shape, corner_radius, inset, deg)
    return dx * t, dy * t, dx, dy, dx, dy


def _paste_3d_baton_at(
    canvas: Image.Image,
    mx: float,
    my: float,
    dx: float,
    dy: float,
    baton_len_ss: float,
    half_w_ss: float,
    lume_rgb: tuple[int, int, int],
    shadow_alpha: int,
) -> None:
    """Stamp a 3D applied chrome baton centered at `(mx, my)` aligned along `(dx, dy)`."""
    rot_ccw = -math.degrees(math.atan2(dy, dx))
    base_sprite = _make_3d_chrome_baton_sprite(baton_len_ss, half_w_ss, lume_rgb, shadow_alpha)

    sh_alpha = base_sprite.split()[3].rotate(rot_ccw, resample=Image.Resampling.BICUBIC, expand=True)
    sh_pad = int(math.ceil(half_w_ss * 2.2))
    sh_canvas = Image.new("L", (sh_alpha.width + sh_pad * 2, sh_alpha.height + sh_pad * 2), 0)
    sh_canvas.paste(sh_alpha, (sh_pad, sh_pad))
    sh_blur = sh_canvas.filter(ImageFilter.GaussianBlur(max(1.0, half_w_ss * 0.58))).point(
        lambda v: int(v * (shadow_alpha / 255.0))
    )
    sh_rgba = Image.new("RGBA", sh_blur.size, (12, 18, 26, 255))
    sh_rgba.putalpha(sh_blur)
    sh_x = int(round(mx - sh_rgba.width / 2.0 + half_w_ss * 0.12))
    sh_y = int(round(my - sh_rgba.height / 2.0 + half_w_ss * 0.58))
    canvas.alpha_composite(sh_rgba, (sh_x, sh_y))

    rot_sprite = base_sprite.rotate(rot_ccw, resample=Image.Resampling.BICUBIC, expand=True)
    canvas.alpha_composite(rot_sprite, (int(round(mx - rot_sprite.width / 2.0)), int(round(my - rot_sprite.height / 2.0))))


def _paste_lume_baton_at(
    canvas: Image.Image,
    mx: float,
    my: float,
    dx: float,
    dy: float,
    baton_len_ss: float,
    half_w_ss: float,
    glow_rgb: tuple[int, int, int],
    halo_strength: float = 0.34,
) -> None:
    rot_ccw = -math.degrees(math.atan2(dy, dx))
    base_sprite = _make_lume_baton_sprite(baton_len_ss, half_w_ss, glow_rgb, halo_strength=halo_strength)
    rot_sprite = base_sprite.rotate(rot_ccw, resample=Image.Resampling.BICUBIC, expand=True)
    canvas.alpha_composite(rot_sprite, (int(round(mx - rot_sprite.width / 2.0)), int(round(my - rot_sprite.height / 2.0))))


def _paste_lume_baton_radial(
    canvas: Image.Image,
    cx_ss: float,
    cy_ss: float,
    deg: float,
    t_out: float,
    baton_len_ss: float,
    half_w_ss: float,
    glow_rgb: tuple[int, int, int],
    halo_strength: float = 0.34,
) -> None:
    rad = math.radians(deg)
    dx, dy = math.sin(rad), -math.cos(rad)
    t_mid = t_out - baton_len_ss / 2.0
    mx = cx_ss + dx * t_mid
    my = cy_ss + dy * t_mid
    rot_ccw = -math.degrees(math.atan2(dy, dx))
    base_sprite = _make_lume_baton_sprite(baton_len_ss, half_w_ss, glow_rgb, halo_strength=halo_strength)
    rot_sprite = base_sprite.rotate(rot_ccw, resample=Image.Resampling.BICUBIC, expand=True)
    canvas.alpha_composite(rot_sprite, (int(round(mx - rot_sprite.width / 2.0)), int(round(my - rot_sprite.height / 2.0))))


# ---------------------------------------------------------------------------
# Authentic Sculpted Chrome Hands (Matched to Macro Refs 1, 2 & 3!)
# ---------------------------------------------------------------------------
def _make_flared_lancet_hand(
    length_px: float,
    blade_hw_px: float,
    hub_r_px: float,
    lume_rgb: tuple[int, int, int],
    is_hour: bool,
    aod: bool = False,
    dark_lume: bool = False,
) -> tuple[Image.Image, int, int]:
    """
    Build the authentic tailless Bauhaus Clock sculpted chrome lancet Hour/Minute hand
    (directly matching Daytime Macro Refs 2 & 3 and Night Lume Macro Refs):
      - NO rear tail behind center arbor!
      - Circular chrome collar/boss around center pivot
      - Smooth concave tangential neck fillets transitioning into slender tapered lancet blade
      - Sharp gothic/ogive chrome spear tip
      - Daytime mode: polished mirror-chrome shading + crisp silver-gray contour + recessed lume
      - Night Lume / OLED AOD mode (`dark_lume=True` or `aod=True`): stealth blackened chrome
        body catching subtle edge sheen + blazing glowing Super-LumiNova channel with soft bloom!
    """
    is_night = dark_lume or aod
    scale_unit = blade_hw_px / (3.45 if is_hour else 2.85)
    extra_pad = 3.8 * scale_unit if is_night else 0.0
    pad_x = max(8, int(math.ceil(hub_r_px + 7.0 * scale_unit + extra_pad)))
    pad_top = max(6, int(math.ceil(5.0 * scale_unit + extra_pad)))
    pad_bot = max(8, int(math.ceil(hub_r_px + 7.0 * scale_unit)))

    w_px = _even(pad_x * 2)
    piv_x = w_px // 2
    piv_y = int(math.ceil(length_px)) + pad_top
    h_px = _even(piv_y + pad_bot)

    cw, ch = w_px * SS, h_px * SS
    cx, py = piv_x * SS, piv_y * SS
    L = length_px * SS
    R_hub = hub_r_px * SS
    hw0 = blade_hw_px * SS
    hw_tip_base = hw0 * 0.84
    tip_len = (13.5 if is_hour else 13.0) * scale_unit * SS

    # Sample smooth half-width profile w(d) for distance d from pivot center (0..L)
    # 1. Circular boss for d in [-R_hub .. R_hub*0.65]
    # 2. Smooth concave fillet neck merging boss tangent into slender blade over d in [R_hub*0.65 .. R_hub*2.25]
    # 3. Slender gently tapered blade up to L - tip_len
    # 4. Graceful ogive/lancet pointed spear tip from L - tip_len to L
    neck_start = R_hub * 0.58
    neck_end = R_hub * 2.25
    tip_start = L - tip_len

    def half_width_at(d: float) -> float:
        if d <= -R_hub or d >= L:
            return 0.0
        if d <= neck_start:
            return math.sqrt(max(0.0, R_hub * R_hub - d * d))
        if d < neck_end:
            # Smooth exponential/cubic concave flare from hub chord down to blade width hw0
            w_s = math.sqrt(max(0.0, R_hub * R_hub - neck_start * neck_start))
            t = (d - neck_start) / max(1e-6, neck_end - neck_start)
            ease = (1.0 - t) ** 2.6
            return hw0 + (w_s - hw0) * ease
        if d < tip_start:
            t = (d - neck_end) / max(1e-6, tip_start - neck_end)
            return hw0 + (hw_tip_base - hw0) * t
        t = (d - tip_start) / max(1e-6, L - tip_start)
        return hw_tip_base * max(0.0, 1.0 - t**1.72)

    # Construct high-density symmetric polygon outline
    left_pts: list[tuple[float, float]] = []
    right_pts: list[tuple[float, float]] = []
    steps = max(120, int(L / 2))
    # Bottom semicircular arc of hub
    for i in range(36):
        ang = math.radians(180.0 - 180.0 * i / 35.0)  # +pi .. 0 around bottom of hub
        # screen y increases downward: d = -R_hub*sin(ang)
        d = -R_hub * math.sin(ang)
        if d > neck_start:
            continue
        x = cx + R_hub * math.cos(ang)
        y = py - d
        if x <= cx:
            left_pts.append((x, y))
        else:
            right_pts.append((x, y))

    # Build clean unified silhouette from bottom hub arc -> neck -> blade -> lancet tip
    poly_r: list[tuple[float, float]] = []
    poly_l: list[tuple[float, float]] = []
    # Bottom arc from -90 deg (bottom) up to neck_start
    ang_neck = math.asin(min(0.99, neck_start / R_hub))
    for i in range(28):
        ang = -math.pi / 2.0 + (ang_neck + math.pi / 2.0) * i / 27.0
        px_r = cx + R_hub * math.cos(ang)
        py_r = py - R_hub * math.sin(ang)
        poly_r.append((px_r, py_r))
        poly_l.append((2 * cx - px_r, py_r))

    for i in range(1, steps + 1):
        d = neck_start + (L - neck_start) * i / steps
        hw = half_width_at(d)
        y = py - d
        poly_r.append((cx + hw, y))
        poly_l.append((cx - hw, y))

    silhouette = poly_r + list(reversed(poly_l[:-1]))

    body_mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(body_mask).polygon(silhouette, fill=255)

    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))

    if is_night:
        # Night Lume & OLED AOD stealth dark-chrome hand with blazing glowing Super-LumiNova channel!
        glow_rgb = _scale_rgb(lume_rgb, 0.86) if aod else lume_rgb
        halo_strength = 0.24 if aod else 0.42

        lume_top = py - (L - tip_len * 0.92)
        lume_bot = py - (neck_end + 1.4 * scale_unit * SS)
        lume_hw = max(1.1, hw0 * 0.44)

        # 1. Stealth dark obsidian-gunmetal cylindrical body (shows sharp dark lancet tip & flared arbor!)
        xs = np.arange(cw, dtype=np.float32)[None, :]
        ys = np.arange(ch, dtype=np.float32)[:, None]
        row_hw = np.full((ch, 1), max(1.0, hw0), dtype=np.float32)
        bm_arr = np.asarray(body_mask)
        for row_y in range(ch):
            nz = np.flatnonzero(bm_arr[row_y] > 32)
            if nz.size > 2:
                row_hw[row_y, 0] = max(2.0, (nz[-1] - nz[0]) / 2.0)

        u = np.clip((xs - cx) / row_hw, -1.0, 1.0)
        dark_lum = np.where(
            u < -0.35,
            24.0 + 18.0 * ((u + 1.0) / 0.65),
            np.where(u < 0.50, 42.0 - 24.0 * ((u + 0.35) / 0.85), 18.0 - 8.0 * ((u - 0.50) / 0.50)),
        )
        r_dist = np.hypot(xs - cx, ys - py)
        boss_norm = np.clip(r_dist / max(1.0, R_hub), 0.0, 1.0)
        boss_dark = 26.0 - 10.0 * boss_norm + 6.0 * np.sin(boss_norm * math.pi * 2.5)
        dark_lum = np.where((r_dist < R_hub * 1.04) & (ys > py - neck_start), 0.65 * boss_dark + 0.35 * dark_lum, dark_lum)

        body_rgba = np.zeros((ch, cw, 4), dtype=np.uint8)
        body_rgba[:, :, 0] = np.clip(dark_lum * 0.88, 0, 255).astype(np.uint8)
        body_rgba[:, :, 1] = np.clip(dark_lum * 0.94, 0, 255).astype(np.uint8)
        body_rgba[:, :, 2] = np.clip(dark_lum * 1.04, 0, 255).astype(np.uint8)
        body_rgba[:, :, 3] = bm_arr
        im.alpha_composite(Image.fromarray(body_rgba, mode="RGBA"))

        # Subtle stealth metallic contour (barely catches ambient glow on tip & concave neck)
        rim_c = (
            min(58, 28 + glow_rgb[0] // 14),
            min(62, 30 + glow_rgb[1] // 14),
            min(66, 32 + glow_rgb[2] // 14),
            220,
        )
        edge_im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        ImageDraw.Draw(edge_im).line(
            silhouette + [silhouette[0]],
            fill=rim_c,
            width=max(1, int(round(0.75 * scale_unit * SS))),
            joint="curve",
        )
        im.alpha_composite(edge_im)

        # Subtle concentric dark arbor ring
        dr_c = ImageDraw.Draw(im)
        r_inner_ring = R_hub * 0.78
        dr_c.ellipse(
            [cx - r_inner_ring, py - r_inner_ring, cx + r_inner_ring, py + r_inner_ring],
            outline=(38, 42, 48, 220),
            width=max(1, int(round(0.7 * scale_unit * SS))),
        )
        if aod:
            # In AOD (no second hand), include subtle dark recessed center axle socket on minute hand
            r_well = R_hub * 0.34
            dr_c.ellipse([cx - r_well, py - r_well, cx + r_well, py + r_well], fill=(8, 10, 12, 255), outline=(44, 48, 54, 220), width=max(1, int(round(0.6 * scale_unit * SS))))

        # 2. Blazing glowing Super-LumiNova channel + soft phosphorescent halo!
        if lume_bot > lume_top + lume_hw * 2.2:
            lume_m = Image.new("L", (cw, ch), 0)
            ImageDraw.Draw(lume_m).rounded_rectangle(
                [cx - lume_hw, lume_top, cx + lume_hw, lume_bot],
                radius=lume_hw,
                fill=255,
            )
            # Soft ambient glow halo radiating outward from lume strip
            blur_r = (2.1 if aod else 3.2) * scale_unit * SS
            halo_a = lume_m.filter(ImageFilter.GaussianBlur(max(1.0, blur_r))).point(
                lambda v: min(255, int(v * halo_strength))
            )
            halo_layer = Image.new("RGBA", (cw, ch), (*glow_rgb, 255))
            halo_layer.putalpha(halo_a)
            im.alpha_composite(halo_layer)

            # Tight inner bloom illuminating channel wall lips
            tight_a = lume_m.filter(ImageFilter.GaussianBlur(max(0.8, 1.0 * scale_unit * SS))).point(
                lambda v: min(255, int(v * (0.55 if aod else 0.75)))
            )
            tight_layer = Image.new("RGBA", (cw, ch), (*glow_rgb, 255))
            tight_layer.putalpha(tight_a)
            im.alpha_composite(tight_layer)

            # Radiant Super-LumiNova fill with hot luminous center spine
            u_lume = np.clip(np.abs(xs - cx) / max(1.0, lume_hw), 0.0, 1.0)
            spine = (1.0 - u_lume) ** 1.4
            lr, lg, lb = glow_rgb
            hr, hg, hb = _hot_core_rgb(glow_rgb, boost=0.28)
            strip_arr = np.zeros((ch, cw, 4), dtype=np.uint8)
            strip_arr[:, :, 0] = np.clip(lr + (hr - lr) * spine, 0, 255).astype(np.uint8)
            strip_arr[:, :, 1] = np.clip(lg + (hg - lg) * spine, 0, 255).astype(np.uint8)
            strip_arr[:, :, 2] = np.clip(lb + (hb - lb) * spine, 0, 255).astype(np.uint8)
            strip_arr[:, :, 3] = np.asarray(lume_m)
            im.alpha_composite(Image.fromarray(strip_arr, mode="RGBA"))

        return im.resize((w_px, h_px), Image.Resampling.LANCZOS), piv_x, piv_y

    # 1. Soft floating 3D drop shadow under hand (gives genuine elevation above dial!)
    sh_blur_r = (2.1 if is_hour else 2.7) * scale_unit * SS
    sh_alpha = body_mask.filter(ImageFilter.GaussianBlur(max(1.0, sh_blur_r))).point(lambda v: int(v * 0.34))
    sh_layer = Image.new("RGBA", (cw, ch), (14, 20, 28, 255))
    sh_layer.putalpha(sh_alpha)
    im.alpha_composite(sh_layer, (int(round(0.6 * scale_unit * SS)), int(round(1.9 * scale_unit * SS))))

    # 2. Cylindrical metallic polished-chrome shading across hand width (bright white-silver center/left, cool steel right bevel)
    xs = np.arange(cw, dtype=np.float32)[None, :]
    ys = np.arange(ch, dtype=np.float32)[:, None]
    # Compute local half-width per scanline for true curved chrome reflection
    row_hw = np.full((ch, 1), max(1.0, hw0), dtype=np.float32)
    bm_arr = np.asarray(body_mask)
    for row_y in range(ch):
        nz = np.flatnonzero(bm_arr[row_y] > 32)
        if nz.size > 2:
            row_hw[row_y, 0] = max(2.0, (nz[-1] - nz[0]) / 2.0)

    u = np.clip((xs - cx) / row_hw, -1.0, 1.0)  # -1 left edge .. 0 center .. +1 right edge
    # Authentic silver chrome reflection matching Macro Image 2:
    # crisp silver edge (-1 -> 158), bright specular white highlight (-0.35 -> 254), subtle brushed metallic right (+0.6 -> 212), rim (+1 -> 142)
    lum = np.where(
        u < -0.35,
        158.0 + 96.0 * ((u + 1.0) / 0.65),
        np.where(
            u < 0.55,
            254.0 - 42.0 * ((u + 0.35) / 0.90),
            212.0 - 70.0 * ((u - 0.55) / 0.45),
        ),
    )
    # Subtle concentric metallic shading on the circular center collar boss
    r_dist = np.hypot(xs - cx, ys - py)
    in_boss = r_dist < R_hub * 1.04
    boss_norm = np.clip(r_dist / max(1.0, R_hub), 0.0, 1.0)
    boss_lum = 250.0 - 28.0 * (boss_norm**1.6) + 10.0 * np.sin(boss_norm * math.pi * 2.5)
    lum = np.where(in_boss & (ys > py - neck_start), 0.65 * boss_lum + 0.35 * lum, lum)

    hand_rgba = np.zeros((ch, cw, 4), dtype=np.uint8)
    hand_rgba[:, :, 0] = np.clip(lum - 3.0, 0, 255).astype(np.uint8)
    hand_rgba[:, :, 1] = np.clip(lum, 0, 255).astype(np.uint8)
    hand_rgba[:, :, 2] = np.clip(lum + 5.0, 0, 255).astype(np.uint8)
    hand_rgba[:, :, 3] = bm_arr
    im.alpha_composite(Image.fromarray(hand_rgba, mode="RGBA"))

    # Crisp thin metallic edge contour (essential so polished white-silver hands pop on pure White dial!)
    edge_im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(edge_im).line(
        silhouette + [silhouette[0]],
        fill=(124, 132, 140, 220),
        width=max(1, int(round(0.75 * scale_unit * SS))),
        joint="curve",
    )
    im.alpha_composite(edge_im)

    # 3. Recessed Super-LumiNova channel starting cleanly above flared hub neck & ending before chrome spear tip!
    lume_top = py - (L - tip_len * 0.92)
    lume_bot = py - (neck_end + 1.4 * scale_unit * SS)
    wall_hw = max(1.6, hw0 * 0.53)
    lume_hw = max(1.1, hw0 * 0.41)

    if lume_bot > lume_top + wall_hw * 2.2:
        dr_l = ImageDraw.Draw(im)
        # Dark recessed metallic bevel groove
        dr_l.rounded_rectangle(
            [cx - wall_hw, lume_top, cx + wall_hw, lume_bot],
            radius=wall_hw,
            fill=(128, 138, 146, 255),
        )
        # Bright inner right catchlight lip
        dr_l.rounded_rectangle(
            [cx - lume_hw * 1.06, lume_top + 0.35 * scale_unit * SS, cx + wall_hw * 0.94, lume_bot - 0.25 * scale_unit * SS],
            radius=lume_hw,
            fill=(244, 250, 252, 255),
        )
        # Plump luminous Super-LumiNova infill in colorway's exact lume tint
        lr, lg, lb = lume_rgb
        dr_l.rounded_rectangle(
            [cx - lume_hw, lume_top + 0.45 * scale_unit * SS, cx + lume_hw, lume_bot - 0.45 * scale_unit * SS],
            radius=lume_hw,
            fill=(lr, lg, lb, 255),
        )

    # Subtle stepped concentric hub ring around center arbor
    dr_c = ImageDraw.Draw(im)
    r_inner_ring = R_hub * 0.78
    dr_c.ellipse(
        [cx - r_inner_ring, py - r_inner_ring, cx + r_inner_ring, py + r_inner_ring],
        outline=(152, 160, 168, 220),
        width=max(1, int(round(0.7 * scale_unit * SS))),
    )

    return im.resize((w_px, h_px), Image.Resampling.LANCZOS), piv_x, piv_y


def _make_chrome_second_hand(
    reach_px: float,
    tail_px: float,
    scale_unit: float,
    dark_mode: bool = False,
) -> tuple[Image.Image, int, int]:
    """
    Build the authentic Bauhaus Clock polished-chrome Second Hand + concentric multi-ring
    machined center arbor & recessed dark axle dimple (directly matching Macro Images 1, 2 & 3!):
      - Ultra-slender tapered mirror-chrome needle reaching minute ticks
      - Rounded-tip tapered chrome counterweight tail (ONLY hand with a tail!)
      - Stepped concentric silver hub + recessed dark-steel center axle pin with specular highlight
      - Soft floating drop shadow
    """
    cap_r_px = max(4.2, 7.6 * scale_unit)
    pad_x = max(7, int(math.ceil(cap_r_px + 6.0 * scale_unit)))
    w_px = _even(pad_x * 2)
    piv_x = w_px // 2
    piv_y = int(math.ceil(reach_px)) + max(5, int(math.ceil(4.0 * scale_unit)))
    h_px = _even(piv_y + int(math.ceil(tail_px + 6.0 * scale_unit)))

    cw, ch = w_px * SS, h_px * SS
    cx, py = piv_x * SS, piv_y * SS
    R_cap = cap_r_px * SS
    s = scale_unit * SS

    # Needle & counterweight silhouette mask
    n_hw_base = 1.45 * s
    n_hw_tip = 0.62 * s
    t_hw_base = 2.05 * s
    t_hw_end = 1.80 * s
    tip_y = py - reach_px * SS
    tail_y = py + tail_px * SS

    sil = Image.new("L", (cw, ch), 0)
    ds = ImageDraw.Draw(sil)
    # Tapered needle forward
    ds.polygon(
        [(cx - n_hw_tip, tip_y), (cx + n_hw_tip, tip_y), (cx + n_hw_base, py), (cx - n_hw_base, py)],
        fill=255,
    )
    ds.ellipse([cx - n_hw_tip, tip_y - n_hw_tip, cx + n_hw_tip, tip_y + n_hw_tip], fill=255)
    # Tapered counterweight tail with smooth rounded end + subtle concave flare into cap!
    ds.polygon(
        [(cx - t_hw_base, py), (cx + t_hw_base, py), (cx + t_hw_end, tail_y - t_hw_end), (cx - t_hw_end, tail_y - t_hw_end)],
        fill=255,
    )
    ds.ellipse([cx - t_hw_end, tail_y - 2 * t_hw_end, cx + t_hw_end, tail_y], fill=255)
    # Smooth neck flares into circular cap
    ds.polygon(
        [(cx - R_cap * 0.56, py + R_cap * 0.72), (cx + R_cap * 0.56, py + R_cap * 0.72), (cx + t_hw_base, py + R_cap * 1.38), (cx - t_hw_base, py + R_cap * 1.38)],
        fill=255,
    )
    ds.polygon(
        [(cx - R_cap * 0.44, py - R_cap * 0.76), (cx + R_cap * 0.44, py - R_cap * 0.76), (cx + n_hw_base, py - R_cap * 1.32), (cx - n_hw_base, py - R_cap * 1.32)],
        fill=255,
    )
    # Center cap boss
    ds.ellipse([cx - R_cap, py - R_cap, cx + R_cap, py + R_cap], fill=255)

    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))

    if dark_mode:
        # Stealth blackened-chrome second hand + dark concentric multi-ring arbor (matching Night Lume macro refs!)
        rim_m = sil.filter(ImageFilter.MaxFilter(3))
        im.paste(Image.new("RGBA", (cw, ch), (40, 45, 52, 235)), (0, 0), rim_m)
        xs = np.arange(cw, dtype=np.float32)[None, :]
        u = np.clip((xs - cx) / max(1.0, t_hw_base), -1.0, 1.0)
        lum = np.where(u < 0.0, 22.0 + 28.0 * (1.0 + u), 50.0 - 34.0 * u)
        bm = np.asarray(sil)
        arr = np.zeros((ch, cw, 4), dtype=np.uint8)
        arr[:, :, 0] = np.clip(lum * 0.90, 0, 255).astype(np.uint8)
        arr[:, :, 1] = np.clip(lum * 0.96, 0, 255).astype(np.uint8)
        arr[:, :, 2] = np.clip(lum * 1.05, 0, 255).astype(np.uint8)
        arr[:, :, 3] = bm
        im.alpha_composite(Image.fromarray(arr, mode="RGBA"))

        dr = ImageDraw.Draw(im)
        dr.ellipse([cx - R_cap, py - R_cap, cx + R_cap, py + R_cap], fill=(22, 25, 29, 255), outline=(46, 52, 58, 255), width=max(1, int(round(0.7 * s))))
        r1 = R_cap * 0.82
        dr.ellipse([cx - r1, py - r1, cx + r1, py + r1], fill=(14, 16, 19, 255), outline=(38, 43, 49, 255), width=max(1, int(round(0.6 * s))))
        r2 = R_cap * 0.60
        dr.ellipse([cx - r2, py - r2, cx + r2, py + r2], fill=(24, 27, 32, 255), outline=(44, 50, 56, 255), width=max(1, int(round(0.5 * s))))
        r_well = R_cap * 0.34
        dr.ellipse([cx - r_well, py - r_well, cx + r_well, py + r_well], fill=(6, 7, 9, 255), outline=(38, 43, 49, 255), width=max(1, int(round(0.5 * s))))
        r_pin = R_cap * 0.19
        dr.ellipse([cx - r_pin, py - r_pin, cx + r_pin, py + r_pin], fill=(38, 43, 49, 255))
        return im.resize((w_px, h_px), Image.Resampling.LANCZOS), piv_x, piv_y

    # 1. Floating drop shadow (highest hand -> soft slightly larger offset)
    sh_a = sil.filter(ImageFilter.GaussianBlur(max(1.0, 2.8 * s))).point(lambda v: int(v * 0.30))
    sh_im = Image.new("RGBA", (cw, ch), (12, 18, 26, 255))
    sh_im.putalpha(sh_a)
    im.alpha_composite(sh_im, (int(round(0.8 * s)), int(round(2.4 * s))))

    # 2. Outer metallic contour (dark silver rim so razor-thin needle pops even on pure #FFFFFF white!)
    rim_m = sil.filter(ImageFilter.MaxFilter(3))
    im.paste(Image.new("RGBA", (cw, ch), (118, 126, 134, 240)), (0, 0), rim_m)

    # 3. Bright cylindrical silver-chrome fill on needle + counterweight
    xs = np.arange(cw, dtype=np.float32)[None, :]
    u = np.clip((xs - cx) / max(1.0, t_hw_base), -1.0, 1.0)
    lum = np.where(u < 0.0, 200.0 + 55.0 * (1.0 + u), 255.0 - 65.0 * u)
    bm = np.asarray(sil)
    arr = np.zeros((ch, cw, 4), dtype=np.uint8)
    arr[:, :, 0] = np.clip(lum - 2.0, 0, 255).astype(np.uint8)
    arr[:, :, 1] = np.clip(lum, 0, 255).astype(np.uint8)
    arr[:, :, 2] = np.clip(lum + 4.0, 0, 255).astype(np.uint8)
    arr[:, :, 3] = bm
    im.alpha_composite(Image.fromarray(arr, mode="RGBA"))

    # 4. Multi-stepped machined chrome center cap + recessed axle dimple (exact match to Macro Image 2!)
    dr = ImageDraw.Draw(im)
    # Outer metallic bevel ring
    dr.ellipse([cx - R_cap, py - R_cap, cx + R_cap, py + R_cap], fill=(224, 230, 236, 255), outline=(122, 130, 138, 255), width=max(1, int(round(0.7 * s))))
    r1 = R_cap * 0.84
    dr.ellipse([cx - r1, py - r1, cx + r1, py + r1], fill=(248, 251, 254, 255), outline=(168, 176, 184, 255), width=max(1, int(round(0.6 * s))))
    r2 = R_cap * 0.62
    dr.ellipse([cx - r2, py - r2, cx + r2, py + r2], fill=(236, 241, 246, 255), outline=(190, 198, 206, 255), width=max(1, int(round(0.5 * s))))
    # Recessed dark steel center axle socket
    r_well = R_cap * 0.34
    dr.ellipse([cx - r_well, py - r_well, cx + r_well, py + r_well], fill=(74, 80, 88, 255), outline=(146, 154, 162, 255), width=max(1, int(round(0.5 * s))))
    # Tiny polished steel axle pin bead inside socket (specular highlight slightly top-left!)
    r_pin = R_cap * 0.21
    dr.ellipse([cx - r_pin, py - r_pin, cx + r_pin, py + r_pin], fill=(166, 174, 182, 255))
    r_hi = max(1.0, R_cap * 0.11)
    dr.ellipse([cx - r_hi * 1.25, py - r_hi * 1.25, cx + r_hi * 0.55, py + r_hi * 0.55], fill=(242, 246, 250, 255))

    return im.resize((w_px, h_px), Image.Resampling.LANCZOS), piv_x, piv_y


# ---------------------------------------------------------------------------
# Dial Surface & Complete Dial Renderer (All 27 Themes: 13 Day + 14 Night Lume)
# ---------------------------------------------------------------------------
def render_bauhaus_dial(
    theme: BauhausTheme,
    w: int,
    h: int,
    shape: str = "rect",
    corner_radius: int = 54,
    aod: bool = False,
) -> Image.Image:
    cw, ch = w * SS, h * SS
    cx, cy = (w / 2.0) * SS, (h / 2.0) * SS
    is_round = shape == "round"
    is_pill = shape == "pill"
    is_lume = (theme.mode == "lume") or aod
    scale = min(w, h) / 320.0
    show_outer_nums = (not aod) and (not is_pill) and (min(w, h) >= 240)
    inset = 5.5 if is_round else (3.5 if is_pill else (6.5 if show_outer_nums else 4.5))

    glow_rgb = theme.lume if theme.mode == "lume" else theme.aod_lume
    if aod:
        glow_rgb = _scale_rgb(glow_rgb, 0.84)

    # 1. Matte sandblasted studio dial backdrop (or pure #000000 OLED black in Night Lume / AOD)
    if is_lume:
        im = Image.new("RGBA", (cw, ch), (0, 0, 0, 255))
    else:
        r0, g0, b0 = theme.bg
        # Deterministic fine matte sandblasted ceramic micro-grain (matched to Images 6..16!)
        rng = np.random.default_rng(abs(hash(theme.slug)) % (2**31))
        noise = rng.normal(0.0, theme.grain, size=(h, w, 1)).astype(np.float32)
        # Extremely subtle soft top-left studio illumination (±2.5 RGB)
        yy = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
        xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
        illum = (-1.6 * xx - 1.8 * yy)[:, :, None] if theme.slug != "bauhaus_white" else np.zeros((h, w, 1), dtype=np.float32)
        base = np.zeros((h, w, 4), dtype=np.uint8)
        base[:, :, 0] = np.clip(r0 + noise[:, :, 0] + illum[:, :, 0], 0, 255).astype(np.uint8)
        base[:, :, 1] = np.clip(g0 + noise[:, :, 0] + illum[:, :, 0], 0, 255).astype(np.uint8)
        base[:, :, 2] = np.clip(b0 + noise[:, :, 0] + illum[:, :, 0], 0, 255).astype(np.uint8)
        base[:, :, 3] = 255
        im = Image.fromarray(base, mode="RGBA").resize((cw, ch), Image.Resampling.BILINEAR)

    # Show outer 05..60 numerals on Round & standard Rect displays (omit on narrow 192px Pill & tiny 176px Square)
    outer_ring_pad = (15.5 if is_round else 14.5) * scale if show_outer_nums else 0.0
    track_inset = inset + outer_ring_pad

    dr = ImageDraw.Draw(im)

    # 2. Outer 60 / 05 / 10 / 15 ... 55 tangentially rotated minute numerals
    if show_outer_nums:
        outer_h_px = max(7.2, 9.6 * scale)
        outer_rgba = (*(_scale_rgb(glow_rgb, 0.18, floor=3) if is_lume else theme.outer_num), 255)
        outer_offset_ss = (outer_ring_pad - outer_h_px * 0.54) * SS
        for h_idx in range(12):
            frac = h_idx / 12.0
            label = "60" if h_idx == 0 else f"{h_idx * 5:02d}"
            px, py, dx, dy, onx, ony = _track_anchor(w, h, shape, corner_radius, track_inset, frac)
            m = bauhaus_number_mask(label, h_px=outer_h_px, stroke_ratio=0.145, track_ratio=0.18)
            # Align tangent to perimeter curve (upright along bottom edge 20..40)
            tan_deg = math.degrees(math.atan2(onx, -ony)) % 360.0
            rot_cw = tan_deg if (tan_deg <= 95.0 or tan_deg >= 265.0) else (tan_deg - 180.0)
            m_rot = m.rotate(-rot_cw, resample=Image.Resampling.BICUBIC, expand=True)
            lx = cx + px + onx * outer_offset_ss
            ly = cy + py + ony * outer_offset_ss
            _paste_colored_mask(im, m_rot, lx, ly, outer_rgba)

    # 3. 48 Fine Rounded-Cap Minute Ticks along concentric track (equal arc-length on Rect!)
    tick_rgb = _scale_rgb(glow_rgb, 0.18 if not aod else 0.14, floor=3) if is_lume else theme.tick
    tick_rgba = (*tick_rgb, 255)
    tick_len = (10.5 if show_outer_nums else 10.0) * scale * SS
    tick_r = (0.95 if aod else 1.05) * scale * SS
    if not (aod and is_pill):
        for m_idx in range(60):
            if m_idx % 5 == 0:
                continue
            px, py, dx, dy, _onx, _ony = _track_anchor(w, h, shape, corner_radius, track_inset, m_idx / 60.0)
            nx, ny = -dy, dx
            x1, y1 = cx + px, cy + py
            x0, y0 = x1 - dx * tick_len, y1 - dy * tick_len
            dr.polygon(
                [
                    (x0 - nx * tick_r, y0 - ny * tick_r),
                    (x0 + nx * tick_r, y0 + ny * tick_r),
                    (x1 + nx * tick_r, y1 + ny * tick_r),
                    (x1 - nx * tick_r, y1 - ny * tick_r),
                ],
                fill=tick_rgba,
            )
            dr.ellipse([x0 - tick_r, y0 - tick_r, x0 + tick_r, y0 + tick_r], fill=tick_rgba)
            dr.ellipse([x1 - tick_r, y1 - tick_r, x1 + tick_r, y1 + tick_r], fill=tick_rgba)

    # 4. 12 Applied 3D Baton Indices (Polished Chrome in Daytime; Stealth Dark-Chrome + Glowing Lume in Night/AOD!)
    baton_len = (19.0 if show_outer_nums else 18.0) * scale * SS
    baton_hw = (3.45 if not aod else 3.05) * scale * SS
    if is_lume:
        halo_str = 0.22 if aod else 0.36
        for h_idx in range(12):
            px, py, dx, dy, _onx, _ony = _track_anchor(w, h, shape, corner_radius, track_inset, h_idx / 12.0)
            mx = cx + px - dx * (baton_len / 2.0)
            my = cy + py - dy * (baton_len / 2.0)
            _paste_lume_baton_at(im, mx, my, dx, dy, baton_len, baton_hw, glow_rgb, halo_strength=halo_str)
    else:
        for h_idx in range(12):
            px, py, dx, dy, _onx, _ony = _track_anchor(w, h, shape, corner_radius, track_inset, h_idx / 12.0)
            mx = cx + px - dx * (baton_len / 2.0)
            my = cy + py - dy * (baton_len / 2.0)
            _paste_3d_baton_at(im, mx, my, dx, dy, baton_len, baton_hw, theme.lume, theme.shadow_alpha)

    # 5. 12 Crisp Wide Geometric Bauhaus Hour Numerals (`12, 1..11`) cleanly inside baton tips
    hours_to_draw = (0, 3, 6, 9) if is_pill else tuple(range(12))
    num_h_px = max(12.0, (22.5 if show_outer_nums else 25.0) * scale)
    radial_gap = (8.5 if is_round else 8.0) * scale * SS

    for h_idx in hours_to_draw:
        label = "12" if h_idx == 0 else str(h_idx)
        px, py, dx, dy, _onx, _ony = _track_anchor(w, h, shape, corner_radius, track_inset, h_idx / 12.0)
        m = bauhaus_number_mask(label, h_px=num_h_px, stroke_ratio=0.145, track_ratio=0.22)
        glyph_inward_half = math.hypot(dx * (m.width / 2.0), dy * (m.height / 2.0))
        inward_dist = baton_len + baton_hw * 0.65 + radial_gap + glyph_inward_half
        nx_c = cx + px - dx * inward_dist
        ny_c = cy + py - dy * inward_dist
        if is_lume:
            _paste_luminous_mask(
                im,
                m,
                nx_c,
                ny_c,
                glow_rgb,
                blur_ss=(1.8 if aod else 2.5) * scale * SS,
                halo_strength=0.20 if aod else 0.34,
            )
        else:
            _paste_colored_mask(im, m, nx_c, ny_c, (*theme.num, 255))

    return im.resize((w, h), Image.Resampling.LANCZOS)


def render_bauhaus_hands(
    theme: BauhausTheme,
    w: int,
    h: int,
    shape: str = "rect",
    aod: bool = False,
) -> dict[str, tuple[Image.Image, int, int]]:
    """Render authentic sculpted chrome (or stealth Night Lume) Bauhaus Hour, Minute, and Second hands."""
    is_round = shape == "round"
    is_pill = shape == "pill"
    is_lume = (theme.mode == "lume") or aod
    scale = min(w, h) / 320.0
    show_outer = (not aod) and (not is_pill) and (min(w, h) >= 240)
    inset = 5.5 if is_round else (3.5 if is_pill else (6.5 if show_outer else 4.5))
    outer_pad = (15.5 if is_round else 14.5) * scale if show_outer else 0.0
    track_r = min(w, h) / 2.0 - inset - outer_pad

    # Calibrated directly from Studio Macro Refs:
    # - Hour hand reaches outer edge of numerals (~0.64-0.68 * track_r)
    # - Minute hand reaches INTO the minute ticks (~0.94-0.96 * track_r)
    # - Second needle reaches minute ticks (~0.96-0.98 * track_r) with ~0.27 * track_r counterweight tail
    hr_reach = max(18.0, track_r * (0.64 if is_round else 0.68))
    mn_reach = max(25.0, track_r * (0.94 if is_round else 0.96))
    sc_reach = max(27.0, track_r * (0.96 if is_round else 0.98))
    sc_tail = max(10.0, track_r * 0.27)

    hand_scale = max(0.55, scale * (1.02 if is_round else 1.00))
    lume_color = (theme.lume if theme.mode == "lume" else theme.aod_lume) if is_lume else theme.lume

    h_im, h_px, h_py = _make_flared_lancet_hand(
        length_px=hr_reach,
        blade_hw_px=3.55 * hand_scale,
        hub_r_px=10.6 * hand_scale,
        lume_rgb=lume_color,
        is_hour=True,
        aod=aod,
        dark_lume=is_lume,
    )
    m_im, m_px, m_py = _make_flared_lancet_hand(
        length_px=mn_reach,
        blade_hw_px=2.85 * hand_scale,
        hub_r_px=9.0 * hand_scale,
        lume_rgb=lume_color,
        is_hour=False,
        aod=aod,
        dark_lume=is_lume,
    )
    out = {
        "hour": (h_im, h_px, h_py),
        "minute": (m_im, m_px, m_py),
    }
    if not aod:
        s_im, s_px, s_py = _make_chrome_second_hand(
            reach_px=sc_reach,
            tail_px=sc_tail,
            scale_unit=hand_scale,
            dark_mode=(theme.mode == "lume"),
        )
        out["second"] = (s_im, s_px, s_py)
    return out


def build_bauhaus_ir(slug: str, dev: TargetDeviceProfile, aod: bool = False) -> KlokFaceIR:
    theme = BAUHAUS_BY_SLUG[slug]
    w, h = dev.width, dev.height
    dial = render_bauhaus_dial(theme, w, h, shape=dev.shape, corner_radius=dev.corner_radius, aod=aod)
    hands = render_bauhaus_hands(theme, w, h, shape=dev.shape, aod=aod)

    h_im, h_px, h_py = hands["hour"]
    m_im, m_px, m_py = hands["minute"]

    layers: list[Layer] = [
        StaticLayer(name="dial", x=0, y=0, image=dial),
        AnalogHandLayer(
            name="hand_hour",
            source=DataSource.HOUR,
            center_x=w // 2,
            center_y=h // 2,
            pivot_x=h_px,
            pivot_y=h_py,
            image=h_im,
            max_value=24,
            max_degrees=7200,
        ),
        AnalogHandLayer(
            name="hand_minute",
            source=DataSource.MINUTE,
            center_x=w // 2,
            center_y=h // 2,
            pivot_x=m_px,
            pivot_y=m_py,
            image=m_im,
            max_value=60,
            max_degrees=3600,
        ),
    ]

    if not aod and "second" in hands:
        s_im, s_px, s_py = hands["second"]
        layers.append(
            AnalogHandLayer(
                name="hand_second",
                source=DataSource.SECOND,
                center_x=w // 2,
                center_y=h // 2,
                pivot_x=s_px,
                pivot_y=s_py,
                image=s_im,
                max_value=60,
                max_degrees=3600,
            )
        )

    ir = KlokFaceIR(
        slug=theme.slug,
        face_id=theme.wf_id,
        title=f"{theme.title} AOD" if aod else theme.title,
        lang="en",
        category="Bauhaus & Minimal",
        strap=theme.strap,
        canvas_width=w,
        canvas_height=h,
        corner_radius=dev.corner_radius,
        background_color=(0, 0, 0, 255) if aod else (*theme.bg, 255),
        layers=layers,
    )
    # Iconic 10:08:13 horological pose matching the uploaded studio reference photos!
    ir.mockup_image = render_ir_mockup(
        ir,
        target_shape_mask=dev,
        sample_values={DataSource.HOUR: 10, DataSource.MINUTE: 8, DataSource.SECOND: 13},
    )
    return ir


# Register ALL 27 exact Bauhaus themes into `PROCEDURAL_ADAPTERS`
for _t in BAUHAUS_THEMES:
    PROCEDURAL_ADAPTERS[_t.slug] = lambda dev, lang="en", aod=False, _s=_t.slug: build_bauhaus_ir(_s, dev, aod)


# ---------------------------------------------------------------------------
# Hourly Color-Shifting Bauhaus Editions (Dark Night Lume & Daytime Ceramic)
# ---------------------------------------------------------------------------
BAUHAUS_HOURLY_DARK_ORDER: tuple[str, ...] = (
    "bauhaus_lume_red",       # 00 / 12
    "bauhaus_lume_aqua",      # 01 / 13
    "bauhaus_lume_orange",    # 02 / 14
    "bauhaus_lume_sky",       # 03 / 15
    "bauhaus_lume_yellow",    # 04 / 16
    "bauhaus_lume_lavender",  # 05 / 17
    "bauhaus_lume_green",     # 06 / 18
    "bauhaus_lume_pink",      # 07 / 19
    "bauhaus_lume_amber",     # 08 / 20
    "bauhaus_lume_lime",      # 09 / 21
    "bauhaus_lume_cyan",      # 10 / 22 (canonical 10:08:13 preview)
    "bauhaus_lume_white",     # 11 / 23
)

BAUHAUS_HOURLY_LIGHT_ORDER: tuple[str, ...] = (
    "bauhaus_white",      # 00 / 12
    "bauhaus_navy",       # 01 / 13
    "bauhaus_peach",      # 02 / 14
    "bauhaus_cyan",       # 03 / 15
    "bauhaus_cream",      # 04 / 16
    "bauhaus_green",      # 05 / 17
    "bauhaus_lavender",   # 06 / 18
    "bauhaus_slate",      # 07 / 19
    "bauhaus_mint",       # 08 / 20
    "bauhaus_mist",       # 09 / 21
    "bauhaus_yellow",     # 10 / 22 (canonical 10:08:13 preview)
    "bauhaus_sage",       # 11 / 23
)

_HOURLY_DIAL_CACHE: dict[tuple[str, int, int, str, int, bool], list[Image.Image]] = {}
_HOURLY_CACHE_MAX = 32


def _get_hourly_dials(slug: str, dev: TargetDeviceProfile, aod: bool) -> list[Image.Image]:
    key = (slug, dev.width, dev.height, dev.shape, dev.corner_radius, aod)
    if key in _HOURLY_DIAL_CACHE:
        return [im.copy() for im in _HOURLY_DIAL_CACHE[key]]
    order = BAUHAUS_HOURLY_DARK_ORDER if slug == "bauhaus_hourly_dark" else BAUHAUS_HOURLY_LIGHT_ORDER
    dials = [
        render_bauhaus_dial(BAUHAUS_BY_SLUG[s], dev.width, dev.height, shape=dev.shape, corner_radius=dev.corner_radius, aod=aod)
        for s in order
    ]
    if len(_HOURLY_DIAL_CACHE) >= _HOURLY_CACHE_MAX:
        _HOURLY_DIAL_CACHE.pop(next(iter(_HOURLY_DIAL_CACHE)))
    _HOURLY_DIAL_CACHE[key] = dials
    return [im.copy() for im in dials]


def build_bauhaus_hourly_ir(slug: str, dev: TargetDeviceProfile, aod: bool = False) -> KlokFaceIR:
    """Build a 12-hour autonomous color-shifting Bauhaus Clock (Dark Night Lume or Daytime Ceramic)."""
    is_dark = slug == "bauhaus_hourly_dark"
    w, h = dev.width, dev.height
    dials = _get_hourly_dials(slug, dev, aod=aod)

    # Dark & AOD use stealth dark-chrome hands with crisp #FFFFFF Super-LumiNova core (legible on all 12 hues).
    # Light Daytime uses universal 3D sculpted polished-chrome hands matching every Daytime Bauhaus dial.
    if is_dark or aod:
        hand_theme = BAUHAUS_BY_SLUG["bauhaus_lume_white"]
    else:
        hand_theme = BAUHAUS_BY_SLUG["bauhaus_white"]
    hands = render_bauhaus_hands(hand_theme, w, h, shape=dev.shape, aod=aod)

    h_im, h_px, h_py = hands["hour"]
    m_im, m_px, m_py = hands["minute"]
    layers: list[Layer] = [
        ImageListLayer(
            name="hourly_dial",
            source=DataSource.HOUR,
            x=0,
            y=0,
            frames=dials,
            values_ranges=[],
        ),
        AnalogHandLayer(
            name="hand_hour",
            source=DataSource.HOUR,
            center_x=w // 2,
            center_y=h // 2,
            pivot_x=h_px,
            pivot_y=h_py,
            image=h_im,
            max_value=24,
            max_degrees=7200,
        ),
        AnalogHandLayer(
            name="hand_minute",
            source=DataSource.MINUTE,
            center_x=w // 2,
            center_y=h // 2,
            pivot_x=m_px,
            pivot_y=m_py,
            image=m_im,
            max_value=60,
            max_degrees=3600,
        ),
    ]
    if not aod and "second" in hands:
        s_im, s_px, s_py = hands["second"]
        layers.append(
            AnalogHandLayer(
                name="hand_second",
                source=DataSource.SECOND,
                center_x=w // 2,
                center_y=h // 2,
                pivot_x=s_px,
                pivot_y=s_py,
                image=s_im,
                max_value=60,
                max_degrees=3600,
            )
        )

    if is_dark:
        title = "Bauhaus Hourly Dark"
        wf_id = "88260971"
        category = "Bauhaus Night Lume"
        strap = "black"
        bg_col = (0, 0, 0, 255)
    else:
        title = "Bauhaus Hourly Light"
        wf_id = "88260972"
        category = "Bauhaus & Minimal"
        strap = "cream"
        bg_col = (0, 0, 0, 255) if aod else (*BAUHAUS_BY_SLUG["bauhaus_yellow"].bg, 255)

    ir = KlokFaceIR(
        slug=slug,
        face_id=wf_id,
        title=f"{title} AOD" if aod else title,
        lang="en",
        category=category,
        strap=strap,
        canvas_width=w,
        canvas_height=h,
        corner_radius=dev.corner_radius,
        background_color=bg_col,
        layers=layers,
    )
    ir.mockup_image = render_ir_mockup(
        ir,
        target_shape_mask=dev,
        sample_values={DataSource.HOUR: 10, DataSource.MINUTE: 8, DataSource.SECOND: 13},
    )
    return ir


PROCEDURAL_ADAPTERS["bauhaus_hourly_dark"] = lambda dev, lang="en", aod=False: build_bauhaus_hourly_ir("bauhaus_hourly_dark", dev, aod=aod)
PROCEDURAL_ADAPTERS["bauhaus_hourly_light"] = lambda dev, lang="en", aod=False: build_bauhaus_hourly_ir("bauhaus_hourly_light", dev, aod=aod)
