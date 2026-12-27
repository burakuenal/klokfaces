"""
Native 4x-Supersampled Vector Multi-Shape Adapter for `minimal_60` (Pure Minimalist 60-Tick Analog).

Brand-free Bauhaus industrial minimalism: 60 evenly balanced perimeter ticks (using uniform
arc-length rounded-rectangle distribution on rectangular screens so all 4 corners are
symmetrically balanced!), pure white baton Hour & Minute hands, and signature cadmium-yellow
Second needle on OLED black — with burn-in-safe AOD.
"""

from __future__ import annotations

import math

from PIL import Image, ImageDraw

from klokfaces.adapters.bauhaus_clock import _track_anchor
from klokfaces.core.catalog import TargetDeviceProfile
from klokfaces.core.ir import AnalogHandLayer, DataSource, KlokFaceIR, Layer, StaticLayer
from klokfaces.core.layout import register_procedural_adapter, render_ir_mockup

SS = 4

C_WHITE = (245, 246, 248, 255)
C_TICK_HR = (176, 180, 188, 255)
C_TICK_MIN = (98, 102, 110, 255)
C_YELLOW = (247, 198, 22, 255)

C_AOD_WHITE = (145, 148, 154, 255)
C_AOD_TICK_HR = (88, 92, 98, 255)
C_AOD_TICK_MIN = (50, 52, 56, 255)
C_AOD_CAP = (118, 120, 126, 255)


def _even(n: int) -> int:
    return max(2, n if n % 2 == 0 else n + 1)


@register_procedural_adapter("minimal_60")
def build_minimal_60_native(dev: TargetDeviceProfile, lang: str = "en", aod: bool = False) -> KlokFaceIR:
    w, h = dev.width, dev.height
    cx, cy = (w / 2.0) * SS, (h / 2.0) * SS
    scale = min(w, h) / 320.0
    inset = 8.0 if dev.is_round else (4.0 if dev.is_pill else 6.0)

    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 255))
    dr = ImageDraw.Draw(im)

    c_hr = C_AOD_TICK_HR if aod else C_TICK_HR
    c_min = C_AOD_TICK_MIN if aod else C_TICK_MIN

    hr_len = (34.0 if dev.is_round else 28.0) * scale * SS
    min_len = (17.0 if dev.is_round else 14.5) * scale * SS
    hr_ht = 1.55 * scale * SS
    min_ht = 0.92 * scale * SS

    for m in range(60):
        is_hr = m % 5 == 0
        if aod and not is_hr:
            continue
        px, py, dx, dy, _onx, _ony = _track_anchor(w, h, dev.shape, dev.corner_radius, inset, m / 60.0)
        nx, ny = -dy, dx
        t_len = hr_len if is_hr else min_len
        ht = hr_ht if is_hr else min_ht
        x1, y1 = cx + px, cy + py
        x0, y0 = x1 - dx * t_len, y1 - dy * t_len
        dr.polygon(
            [
                (x0 - nx * ht, y0 - ny * ht),
                (x0 + nx * ht, y0 + ny * ht),
                (x1 + nx * ht, y1 + ny * ht),
                (x1 - nx * ht, y1 - ny * ht),
            ],
            fill=c_hr if is_hr else c_min,
        )

    dial = im.resize((w, h), Image.Resampling.LANCZOS)

    max_r = min(w, h) / 2.0 - inset
    inner_r = max_r - 32.0 * scale
    hour_len = max(18, int(round(inner_r * 0.72)))
    min_len_px = max(24, int(round(inner_r * 0.96)))
    sec_len_px = max(28, int(round(max_r - 8.0 * scale)))
    col_main = C_AOD_WHITE if aod else C_WHITE

    hw_h = max(1.6, 4.6 * scale)
    w_h = _even(int(math.ceil(hw_h * 2 + 6)))
    piv_yh = hour_len + 2
    h_h = _even(piv_yh + max(8, int(14 * scale)))
    im_h = Image.new("RGBA", (w_h * SS, h_h * SS), (0, 0, 0, 0))
    ImageDraw.Draw(im_h).rectangle(
        [(w_h // 2) * SS - hw_h * SS, piv_yh * SS - hour_len * SS, (w_h // 2) * SS + hw_h * SS, piv_yh * SS],
        fill=col_main,
    )

    hw_m = max(1.2, 3.2 * scale)
    w_m = _even(int(math.ceil(hw_m * 2 + 6)))
    piv_ym = min_len_px + 2
    h_m = _even(piv_ym + max(8, int(14 * scale)))
    im_m = Image.new("RGBA", (w_m * SS, h_m * SS), (0, 0, 0, 0))
    dr_m = ImageDraw.Draw(im_m)
    dr_m.rectangle(
        [(w_m // 2) * SS - hw_m * SS, piv_ym * SS - min_len_px * SS, (w_m // 2) * SS + hw_m * SS, piv_ym * SS],
        fill=col_main,
    )
    if aod:
        cr = max(3.0, 8.5 * scale) * SS
        dr_m.ellipse([(w_m // 2) * SS - cr, piv_ym * SS - cr, (w_m // 2) * SS + cr, piv_ym * SS + cr], fill=C_AOD_CAP)

    layers: list[Layer] = [
        StaticLayer(name="dial", x=0, y=0, image=dial),
        AnalogHandLayer(
            name="hand_hour",
            source=DataSource.HOUR,
            center_x=w // 2,
            center_y=h // 2,
            pivot_x=w_h // 2,
            pivot_y=piv_yh,
            image=im_h.resize((w_h, h_h), Image.Resampling.LANCZOS),
            max_value=24,
            max_degrees=7200,
        ),
        AnalogHandLayer(
            name="hand_minute",
            source=DataSource.MINUTE,
            center_x=w // 2,
            center_y=h // 2,
            pivot_x=w_m // 2,
            pivot_y=piv_ym,
            image=im_m.resize((w_m, h_m), Image.Resampling.LANCZOS),
            max_value=60,
            max_degrees=3600,
        ),
    ]

    if not aod:
        cap_r_px = max(4.0, 10.2 * scale)
        nw = max(1.0, 2.0 * scale)
        w_s = _even(int(math.ceil(cap_r_px * 2 + 6)))
        piv_ys = sec_len_px + 2
        h_s = _even(piv_ys + int(math.ceil(cap_r_px + 6)))
        im_s = Image.new("RGBA", (w_s * SS, h_s * SS), (0, 0, 0, 0))
        dr_s = ImageDraw.Draw(im_s)
        cxs, pys = (w_s // 2) * SS, piv_ys * SS
        gap = max(6.0, 18.0 * scale) * SS
        dr_s.rounded_rectangle(
            [cxs - nw * SS, pys - sec_len_px * SS, cxs + nw * SS, pys - gap],
            radius=nw * SS,
            fill=C_YELLOW,
        )
        cr = cap_r_px * SS
        dr_s.ellipse([cxs - cr, pys - cr, cxs + cr, pys + cr], fill=C_YELLOW)
        layers.append(
            AnalogHandLayer(
                name="hand_second",
                source=DataSource.SECOND,
                center_x=w // 2,
                center_y=h // 2,
                pivot_x=w_s // 2,
                pivot_y=piv_ys,
                image=im_s.resize((w_s, h_s), Image.Resampling.LANCZOS),
                max_value=60,
                max_degrees=3600,
            )
        )

    ir = KlokFaceIR(
        slug="minimal_60",
        face_id="88260903",
        title="Minimal 60 AOD" if aod else "Minimal 60",
        lang="en",
        category="Bauhaus & Minimal",
        strap="black",
        canvas_width=w,
        canvas_height=h,
        corner_radius=dev.corner_radius,
        background_color=(0, 0, 0, 255),
        layers=layers,
    )
    ir.mockup_image = render_ir_mockup(ir, target_shape_mask=dev)
    return ir
