"""
Native 4x-Supersampled Vector Multi-Shape Adapter for `azure_sweep`.

Brand-free 60-second electric-azure perimeter sweep watchface with bold stacked
geometric HH / MM numerals:
  - Round screens: FULL circular electric-azure sweep ring hugging the round bezel
    edge-to-edge (zero rectangular frame inside a circle, zero outer gaps!)
  - Rect & Pill screens: full-bleed rounded-rectangle / pill perimeter sweep ring
    hugging the exact screen shape and corner radius edge-to-edge
  - OLED AOD: burn-in-safe dimmed stacked numerals + subtle thin outer perimeter outline (<12% OPR)
"""

from __future__ import annotations

import math

from PIL import Image, ImageDraw

from klokfaces.core.catalog import TargetDeviceProfile
from klokfaces.core.ir import (
    DataSource,
    DigitalNumberLayer,
    KlokFaceIR,
    Layer,
    RotationalMaskLayer,
    StaticLayer,
    TextAlign,
)
from klokfaces.core.layout import register_procedural_adapter, render_ir_mockup

SS = 4

C_BLACK = (0, 0, 0, 255)
C_AZURE_ON = (20, 174, 255, 255)
C_AZURE_OFF = (11, 66, 94, 255)
C_WHITE = (246, 248, 252, 255)

C_AOD_DIGIT = (146, 152, 160, 255)
C_AOD_RING = (22, 68, 92, 255)


def _draw_arc_poly(
    dr: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    a0_deg: float,
    a1_deg: float,
    w: float,
    col: tuple[int, int, int, int],
    steps: int = 44,
) -> None:
    """Analytical swept ribbon polygon along an elliptical arc (zero Pillow thick-line notches!)."""
    r = w / 2.0
    outer: list[tuple[float, float]] = []
    inner: list[tuple[float, float]] = []
    pts: list[tuple[float, float]] = []
    for i in range(steps + 1):
        a = math.radians(a0_deg + (a1_deg - a0_deg) * i / steps)
        ca, sa = math.cos(a), math.sin(a)
        px, py = cx + rx * ca, cy + ry * sa
        pts.append((px, py))
        # Outward unit normal to ellipse (rx*cos a, ry*sin a) is proportional to (ry*cos a, rx*sin a)
        nx, ny = ry * ca, rx * sa
        nlen = math.hypot(nx, ny) or 1.0
        nx, ny = nx / nlen, ny / nlen
        outer.append((px + nx * r, py + ny * r))
        inner.append((px - nx * r, py - ny * r))
    ribbon = outer + list(reversed(inner))
    if len(ribbon) >= 3:
        dr.polygon(ribbon, fill=col)
    for px, py in (pts[0], pts[-1]):
        dr.ellipse([px - r, py - r, px + r, py + r], fill=col)


def _draw_seg(
    dr: ImageDraw.ImageDraw,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    w: float,
    col: tuple[int, int, int, int],
) -> None:
    r = w / 2.0
    dr.line([(x0, y0), (x1, y1)], fill=col, width=max(1, int(round(w))))
    dr.ellipse([x0 - r, y0 - r, x0 + r, y0 + r], fill=col)
    dr.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill=col)


def _render_stacked_digit(
    digit: str,
    cell_w: int,
    cell_h: int,
    color: tuple[int, int, int, int],
) -> Image.Image:
    """Crisp 4x-supersampled geometric tall rounded numeral (0..9) for stacked HH / MM."""
    cw, ch = cell_w * SS, cell_h * SS
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)

    sw = max(4.0, min(cw, ch) * 0.145)
    mx = sw * 0.68
    my = sw * 0.62
    x0, x1 = mx, cw - mx
    y0, y1 = my, ch - my
    gw, gh = x1 - x0, y1 - y0
    xm = (x0 + x1) / 2.0
    ym = (y0 + y1) / 2.0
    r_w = gw * 0.48
    r_h = min(gh * 0.28, r_w)

    def rrect_outline(rx0: float, ry0: float, rx1: float, ry1: float, rad: float) -> None:
        rad = max(2.0, min(rad, (rx1 - rx0) / 2.0, (ry1 - ry0) / 2.0))
        dr.rounded_rectangle([rx0, ry0, rx1, ry1], radius=rad, outline=color, width=max(2, int(round(sw))))

    if digit == "0":
        rrect_outline(x0, y0, x1, y1, gw * 0.46)
    elif digit == "1":
        stem_x = x0 + gw * 0.60
        _draw_seg(dr, stem_x, y0 + sw * 0.35, stem_x, y1 - sw * 0.2, sw, color)
        # Graceful curved top flag matching the iconic stacked '1'
        _draw_arc_poly(
            dr,
            stem_x - gw * 0.36,
            y0 + gh * 0.25,
            gw * 0.36,
            gh * 0.23,
            -90.0,
            -12.0,
            sw,
            color,
        )
    elif digit == "2":
        top_r = min(gw * 0.46, gh * 0.26)
        _draw_arc_poly(dr, xm, y0 + top_r, gw * 0.46, top_r, -165.0, 22.0, sw, color)
        # Diagonal sweep down-left to flat baseline
        ax = xm + gw * 0.46 * math.cos(math.radians(22.0))
        ay = y0 + top_r + top_r * math.sin(math.radians(22.0))
        _draw_seg(dr, ax, ay, x0 + sw * 0.2, y1 - sw * 0.25, sw, color)
        _draw_seg(dr, x0 + sw * 0.2, y1 - sw * 0.25, x1 - sw * 0.1, y1 - sw * 0.25, sw, color)
    elif digit == "3":
        r_t = gh * 0.24
        r_b = gh * 0.26
        _draw_arc_poly(dr, xm, y0 + r_t, gw * 0.45, r_t, -162.0, 88.0, sw, color)
        _draw_arc_poly(dr, xm, y1 - r_b, gw * 0.47, r_b, -88.0, 165.0, sw, color)
    elif digit == "4":
        vx = x0 + gw * 0.72
        by = y0 + gh * 0.66
        _draw_seg(dr, vx, y0 + sw * 0.2, vx, y1 - sw * 0.2, sw, color)
        _draw_seg(dr, x0 + sw * 0.2, by, x1 - sw * 0.1, by, sw, color)
        _draw_seg(dr, x0 + sw * 0.2, by, vx - sw * 0.25, y0 + sw * 0.25, sw, color)
    elif digit == "5":
        _draw_seg(dr, x1 - sw * 0.15, y0 + sw * 0.2, x0 + sw * 0.25, y0 + sw * 0.2, sw, color)
        _draw_seg(dr, x0 + sw * 0.25, y0 + sw * 0.2, x0 + sw * 0.20, y0 + gh * 0.44, sw, color)
        r_b = gh * 0.29
        _draw_arc_poly(dr, xm + gw * 0.02, y1 - r_b, gw * 0.47, r_b, -125.0, 155.0, sw, color)
    elif digit == "6":
        r_b = gh * 0.28
        _draw_arc_poly(dr, xm, y1 - r_b, gw * 0.47, r_b, 0.0, 360.0, sw, color, steps=40)
        _draw_arc_poly(dr, xm + gw * 0.06, y0 + gh * 0.56, gw * 0.52, gh * 0.54, 175.0, 265.0, sw, color)
    elif digit == "7":
        _draw_seg(dr, x0 + sw * 0.15, y0 + sw * 0.2, x1 - sw * 0.15, y0 + sw * 0.2, sw, color)
        _draw_seg(dr, x1 - sw * 0.15, y0 + sw * 0.2, x0 + gw * 0.34, y1 - sw * 0.2, sw, color)
    elif digit == "8":
        r_t = gh * 0.23
        r_b = gh * 0.27
        _draw_arc_poly(dr, xm, y0 + r_t, gw * 0.43, r_t, 0.0, 360.0, sw, color, steps=36)
        _draw_arc_poly(dr, xm, y1 - r_b, gw * 0.47, r_b, 0.0, 360.0, sw, color, steps=36)
    elif digit == "9":
        r_t = gh * 0.28
        _draw_arc_poly(dr, xm, y0 + r_t, gw * 0.47, r_t, 0.0, 360.0, sw, color, steps=40)
        _draw_arc_poly(dr, xm - gw * 0.06, y1 - gh * 0.56, gw * 0.52, gh * 0.54, -5.0, 85.0, sw, color)

    return im.resize((cell_w, cell_h), Image.Resampling.LANCZOS)


def _render_perimeter_ring(
    w: int,
    h: int,
    shape: str,
    corner_radius: int,
    ring_w_px: float,
    inset_px: float,
    color: tuple[int, int, int, int],
) -> Image.Image:
    """Render full-bleed circular, rounded-rect, or pill outer perimeter ring at 4x SS."""
    cw, ch = w * SS, h * SS
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    rw = max(2, int(round(ring_w_px * SS)))
    ins = inset_px * SS

    if shape == "round":
        d = min(cw, ch) - 2.0 * ins
        ox = (cw - d) / 2.0
        oy = (ch - d) / 2.0
        dr.ellipse([ox, oy, ox + d, oy + d], outline=color, width=rw)
    else:
        max_r = min(cw - 2.0 * ins, ch - 2.0 * ins) / 2.0
        r = max(4.0, min(corner_radius * SS - ins * 0.6, max_r))
        dr.rounded_rectangle([ins, ins, cw - ins, ch - ins], radius=r, outline=color, width=rw)

    return im.resize((w, h), Image.Resampling.LANCZOS)


@register_procedural_adapter("azure_sweep")
def build_azure_sweep_native(dev: TargetDeviceProfile, lang: str = "en", aod: bool = False) -> KlokFaceIR:
    w, h = dev.width, dev.height
    min_dim = min(w, h)
    scale = min_dim / 320.0

    # Full-bleed perimeter ring hugging the exact screen shape (full circle on round watches!)
    inset_px = max(2.5, 4.0 * scale) if dev.is_round else max(2.5, 3.5 * scale)
    ring_w_px = max(6.0, min_dim * (0.044 if dev.is_round else (0.048 if not dev.is_pill else 0.055)))

    dial_bg = Image.new("RGBA", (w, h), C_BLACK)
    layers: list[Layer] = [StaticLayer(name="dial", x=0, y=0, image=dial_bg)]

    if aod:
        # Burn-in-safe OLED AOD: subtle thin perimeter guide + dimmed stacked HH / MM (<10% OPR)
        aod_ring = _render_perimeter_ring(
            w, h, dev.shape, dev.corner_radius, ring_w_px=max(2.0, ring_w_px * 0.28), inset_px=inset_px, color=C_AOD_RING
        )
        layers.append(StaticLayer(name="aod_ring", x=0, y=0, image=aod_ring))
    else:
        bg_ring = _render_perimeter_ring(
            w, h, dev.shape, dev.corner_radius, ring_w_px=ring_w_px, inset_px=inset_px, color=C_AZURE_OFF
        )
        fg_ring = _render_perimeter_ring(
            w, h, dev.shape, dev.corner_radius, ring_w_px=ring_w_px, inset_px=inset_px, color=C_AZURE_ON
        )
        layers.append(
            RotationalMaskLayer(
                name="second_sweep_ring",
                source=DataSource.SECOND,
                x=0,
                y=0,
                foreground=fg_ring,
                background=bg_ring,
                pivot_x=w // 2,
                pivot_y=h // 2,
                max_value=60,
                max_degrees=3600,
            )
        )

    # Stacked giant white geometric HH (top) & MM (bottom) centered generously inside the ring
    inner_avail_w = w - 2.0 * (inset_px + ring_w_px) - max(10.0, 14.0 * scale)
    inner_avail_h = h - 2.0 * (inset_px + ring_w_px) - max(10.0, 14.0 * scale)
    if dev.is_round:
        # Inscribed safe box inside circular inner ring radius
        r_in = min_dim / 2.0 - inset_px - ring_w_px - max(6.0, 8.0 * scale)
        box_w = r_in * 1.44
        box_h = r_in * 1.56
    elif dev.is_pill:
        box_w = inner_avail_w * 0.92
        box_h = min(inner_avail_h * 0.56, box_w * 1.45)
    else:
        box_w = inner_avail_w * 0.78
        box_h = inner_avail_h * 0.76

    spacing = max(2, int(round(box_w * 0.045)))
    row_gap = max(4, int(round(box_h * 0.075)))
    digit_h = max(18, int(round((box_h - row_gap) / 2.0)))
    digit_w = max(14, int(round(min((box_w - spacing) / 2.0, digit_h * 0.74))))
    digit_h = max(18, int(round(min(digit_h, digit_w / 0.64))))

    d_col = C_AOD_DIGIT if aod else C_WHITE
    digits = [_render_stacked_digit(str(d), digit_w, digit_h, d_col) for d in range(10)]

    total_stack_h = digit_h * 2 + row_gap
    y_hr = (h - total_stack_h) // 2
    y_mn = y_hr + digit_h + row_gap

    layers.append(
        DigitalNumberLayer(
            name="hour_stacked",
            source=DataSource.HOUR,
            x=w // 2,
            y=y_hr,
            digits=digits,
            max_digits=2,
            align=TextAlign.CENTER,
            zero_pad=True,
            spacing=spacing,
        )
    )
    layers.append(
        DigitalNumberLayer(
            name="minute_stacked",
            source=DataSource.MINUTE,
            x=w // 2,
            y=y_mn,
            digits=digits,
            max_digits=2,
            align=TextAlign.CENTER,
            zero_pad=True,
            spacing=spacing,
        )
    )

    ir = KlokFaceIR(
        slug="azure_sweep",
        face_id="88260906",
        title="Azure Sweep AOD" if aod else "Azure Sweep",
        lang="en",
        category="Classic & Luxury",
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
        sample_values={DataSource.HOUR: 10, DataSource.MINUTE: 9, DataSource.SECOND: 35},
    )
    return ir
