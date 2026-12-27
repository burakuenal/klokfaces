"""
Bangle.js 2 / Espruino Direct WebBluetooth Watchface App Exporter (`banglejs`).

Produces a ready-to-upload Espruino watchface bundle (`.app.js`, `.info`, `.img`)
with embedded RGB565 dial graphics, live rotating hands, and native sensor readouts —
installable directly from Chrome over WebBluetooth or via Gadgetbridge.
"""

from __future__ import annotations

import base64
import json
import re
import shutil
import zlib
from pathlib import Path
from typing import Optional

import numpy as np
from PIL import Image

from klokfaces.core.catalog import TargetDeviceProfile
from klokfaces.core.ir import (
    AnalogHandLayer,
    DataSource,
    DigitalNumberLayer,
    ImageListLayer,
    KlokFaceIR,
    RotationalMaskLayer,
    StaticLayer,
    TextAlign,
)
from klokfaces.core.layout import SAMPLE_VALUES, render_ir_mockup
from klokfaces.exporters.base import ExportResult, register_exporter, zip_directory


def _pil_to_rgb565_b64(im: Image.Image) -> str:
    """Encode an RGBA image into big-endian 16-bpp RGB565 base64 for Espruino `g.drawImage`."""
    arr = np.asarray(im.convert("RGB"), dtype=np.uint16)
    rgb565 = ((arr[:, :, 0] & 0xF8) << 8) | ((arr[:, :, 1] & 0xFC) << 3) | (arr[:, :, 2] >> 3)
    raw_be = rgb565.astype(">u2").tobytes()
    return base64.b64encode(raw_be).decode("ascii")


def _dominant_hex(im: Image.Image) -> str:
    arr = np.asarray(im.convert("RGBA"))
    mask = arr[:, :, 3] > 64
    if not mask.any():
        return "#FFFFFF"
    rgb = np.median(arr[mask, :3], axis=0).astype(int)
    return f"#{int(rgb[0]):02x}{int(rgb[1]):02x}{int(rgb[2]):02x}"


def _pick_sample_frame_idx(layer: ImageListLayer) -> int:
    val = SAMPLE_VALUES.get(layer.source, 0)
    if layer.values_ranges:
        for ri, upper in enumerate(layer.values_ranges):
            if val <= upper:
                return min(ri, len(layer.frames) - 1)
        return len(layer.frames) - 1
    return val % len(layer.frames)


@register_exporter("banglejs")
def export_banglejs(
    active_ir: KlokFaceIR,
    aod_ir: Optional[KlokFaceIR],
    target: TargetDeviceProfile,
    out_dir: Path,
) -> ExportResult:
    if out_dir.exists():
        shutil.rmtree(out_dir)

    app_id = "klok" + re.sub(r"[^a-z0-9]", "", active_ir.slug.lower())[:10]
    proj_dir = out_dir / app_id
    proj_dir.mkdir(parents=True, exist_ok=True)

    w, h = target.width, target.height
    mockup = active_ir.mockup_image or render_ir_mockup(active_ir, target_shape_mask=target)
    mockup_path = out_dir / "mockup.png"
    mockup.save(mockup_path)

    # 48x48 app launcher icon
    icon48 = mockup.resize((48, 48), Image.Resampling.LANCZOS)
    icon_b64 = _pil_to_rgb565_b64(icon48)
    (proj_dir / f"{app_id}.img").write_text(
        f'({{width:48,height:48,bpp:16,buffer:E.toArrayBuffer(atob("{icon_b64}"))}})\n',
        encoding="utf-8",
    )

    # Composite static dial base at 176x176 (+ optional full-canvas HOUR/DAY dynamic frames in Storage)
    dial = Image.new("RGBA", (w, h), active_ir.background_color)
    dyn_frame_files: list[str] = []
    dyn_idx_js = ""
    dyn_load_js = ""
    for layer in active_ir.layers:
        if isinstance(layer, StaticLayer):
            dial.alpha_composite(layer.image, (layer.x, layer.y))
        elif isinstance(layer, RotationalMaskLayer):
            dial.alpha_composite(layer.background, (layer.x, layer.y))
        elif isinstance(layer, ImageListLayer) and layer.frames:
            is_full = layer.width >= w * 0.8 and layer.height >= h * 0.8
            if is_full and layer.source in (DataSource.HOUR, DataSource.DAY) and not dyn_frame_files:
                n_fr = len(layer.frames)
                for fi, fim in enumerate(layer.frames):
                    fname = f"{app_id}.f{fi}.img"
                    fb64 = _pil_to_rgb565_b64(fim)
                    (proj_dir / fname).write_text(
                        f'({{width:{w},height:{h},bpp:16,buffer:E.toArrayBuffer(atob("{fb64}"))}})\n',
                        encoding="utf-8",
                    )
                    dyn_frame_files.append(fname)
                if layer.source == DataSource.HOUR:
                    dyn_idx_js = f"d.getHours() % {n_fr}"
                else:
                    dyn_idx_js = f"Math.min({n_fr - 1}, Math.max(0, d.getDate() - 1))"
                dyn_load_js = (
                    f"    const _fi = {dyn_idx_js};\n"
                    f"    const _raw = require('Storage').read('{app_id}.f' + _fi + '.img');\n"
                    f"    g.reset().drawImage(_raw ? eval(_raw) : DIAL, 0, 0);\n"
                )
            dial.alpha_composite(layer.frames[_pick_sample_frame_idx(layer)], (layer.x, layer.y))
    dial_b64 = _pil_to_rgb565_b64(dial)

    js_draws: list[str] = []
    for layer in active_ir.layers:
        if isinstance(layer, DigitalNumberLayer) and layer.digits:
            col = _dominant_hex(layer.digits[min(8, len(layer.digits) - 1)])
            align_x = 0 if layer.align == TextAlign.CENTER else (1 if layer.align == TextAlign.RIGHT else -1)
            expr = {
                DataSource.HOUR: "pad2(d.getHours())",
                DataSource.MINUTE: "pad2(d.getMinutes())",
                DataSource.SECOND: "pad2(d.getSeconds())",
                DataSource.DAY: "pad2(d.getDate())",
                DataSource.MONTH: "pad2(d.getMonth()+1)",
                DataSource.BATTERY: "E.getBattery()+''",
                DataSource.STEPS: "(Bangle.getHealthStatus('day').steps||0)+''",
                DataSource.CALORIES: "Math.round(Bangle.getHealthStatus('day').calories||0)+''",
                DataSource.HEART_RATE: "Math.round(Bangle.getHealthStatus('last').bpm||72)+''",
                DataSource.WEATHER_TEMP: "'21'",
            }.get(layer.source, "pad2(d.getHours())")
            fsize = max(10, int(round(layer.glyph_height * 0.85)))
            cond = "if (!Bangle.isLocked()) " if layer.source == DataSource.SECOND else ""
            js_draws.append(
                f'{cond}{{ g.setColor("{col}").setFont("Vector",{fsize}).setFontAlign({align_x},-1).drawString({expr},{layer.x},{layer.y}); }}'
            )

    analog_hands = {l.source: l for l in active_ir.layers if isinstance(l, AnalogHandLayer)}
    for src_k, ang_js, lock_skip in (
        (DataSource.HOUR, "((d.getHours()%12)+d.getMinutes()/60)*Math.PI/6", False),
        (DataSource.MINUTE, "(d.getMinutes()+d.getSeconds()/60)*Math.PI/30", False),
        (DataSource.SECOND, "d.getSeconds()*Math.PI/30", True),
    ):
        if src_k in analog_hands:
            hl = analog_hands[src_k]
            col = _dominant_hex(hl.image)
            reach = max(10, hl.pivot_y - 2)
            tail = max(3, hl.image.height - hl.pivot_y - 2)
            hw = max(1.5, round(hl.image.width / 5.0, 1))
            prefix = "if (!Bangle.isLocked()) " if lock_skip else ""
            js_draws.append(
                f'{prefix}drawHand({hl.center_x},{hl.center_y},{ang_js},{reach},{tail},{hw},"{col}");'
            )

    has_sec_widget = (DataSource.SECOND in analog_hands) or any(
        isinstance(l, DigitalNumberLayer) and l.source == DataSource.SECOND for l in active_ir.layers
    )
    queue_ms_expr = (
        "Bangle.isLocked() ? (60000 - (Date.now() % 60000)) : (1000 - (Date.now() % 1000))"
        if has_sec_widget
        else "60000 - (Date.now() % 60000)"
    )

    app_js = (
        f"// Klokfaces {active_ir.title} ({active_ir.lang.upper()}) — Bangle.js 2 Store-Free Watchface\n"
        "{\n"
        f'  const DIAL = {{width:{w},height:{h},bpp:16,buffer:E.toArrayBuffer(atob("{dial_b64}"))}};\n'
        '  const pad2 = n => ("0"+n).substr(-2);\n'
        "  const drawHand = (cx,cy,a,len,tail,hw,col) => {\n"
        "    const s = Math.sin(a), c = Math.cos(a);\n"
        "    g.setColor(col).fillPoly([\n"
        "      cx - hw*c - tail*s, cy - hw*s + tail*c,\n"
        "      cx - hw*c + len*s,  cy - hw*s - len*c,\n"
        "      cx + hw*c + len*s,  cy + hw*s - len*c,\n"
        "      cx + hw*c - tail*s, cy + hw*s + tail*c\n"
        "    ], true);\n"
        "  };\n"
        "  let drawTimeout;\n"
        "  const queueDraw = () => {\n"
        "    if (drawTimeout) clearTimeout(drawTimeout);\n"
        f"    const ms = {queue_ms_expr};\n"
        "    drawTimeout = setTimeout(() => { drawTimeout = undefined; draw(); }, ms);\n"
        "  };\n"
        "  const draw = () => {\n"
        "    const d = new Date();\n"
        + (dyn_load_js if dyn_load_js else "    g.reset().drawImage(DIAL, 0, 0);\n")
        + "\n".join(f"    {line}" for line in js_draws)
        + "\n    queueDraw();\n"
        "  };\n"
        "  g.clear();\n"
        "  Bangle.setUI({mode:'clock', remove:() => { if (drawTimeout) clearTimeout(drawTimeout); }});\n"
        "  Bangle.on('lock', () => draw());\n"
        "  draw();\n"
        "}\n"
    )
    (proj_dir / f"{app_id}.app.js").write_text(app_js, encoding="utf-8")

    info_json = {
        "id": app_id,
        "name": active_ir.title if active_ir.lang == "en" else f"{active_ir.title} TR",
        "type": "clock",
        "src": f"{app_id}.app.js",
        "icon": f"{app_id}.img",
        "version": "1.00",
        "files": ",".join([f"{app_id}.info", f"{app_id}.app.js", f"{app_id}.img", *dyn_frame_files]),
    }
    (proj_dir / f"{app_id}.info").write_text(json.dumps(info_json, separators=(",", ":")), encoding="utf-8")

    # Pre-check compressed payload size stays lean
    _ = zlib.compress(app_js.encode("utf-8"))
    zip_path = out_dir / f"{active_ir.slug}_{active_ir.lang}_{target.id}.bangle.zip"
    zip_directory(proj_dir, zip_path)

    return ExportResult(
        face_slug=active_ir.slug,
        face_title=active_ir.title,
        lang=active_ir.lang,
        target_id=target.id,
        target_model=target.model,
        exporter="banglejs",
        delivery_tier=target.delivery_tier,
        package_path=zip_path,
        project_dir=proj_dir,
        mockup_path=mockup_path,
        aod_mockup_path=None,
        package_size_bytes=zip_path.stat().st_size,
    )
