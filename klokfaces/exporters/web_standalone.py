"""
Universal Standalone HTML5 Canvas Watchface Exporter (`web-standalone`, `.html`).

Embeds Active + OLED AOD dials, analog hand sprites (exact pivots), and digital glyph
strips as base64 data URIs inside ONE offline single-file `.html` watchface with live
60fps hands and interactive Active/AOD, Round/Rect Bezel, and Fullscreen controls.
Runs on any browser, iOS StandBy, Android watch browser, desktop kiosk, or OBS overlay.
"""

from __future__ import annotations

import base64
import html
import io
import json
import shutil
from pathlib import Path
from typing import Optional

from PIL import Image

from klokfaces.core.catalog import TargetDeviceProfile
from klokfaces.core.ir import (
    AnalogHandLayer,
    DigitalNumberLayer,
    ImageListLayer,
    KlokFaceIR,
    RotationalMaskLayer,
    StaticLayer,
)
from klokfaces.core.layout import render_ir_mockup
from klokfaces.exporters.base import ExportResult, register_exporter


def _png_data_uri(im: Image.Image) -> str:
    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _flatten_dial(ir: KlokFaceIR, w: int, h: int, bg: tuple[int, int, int, int]) -> Image.Image:
    dial = Image.new("RGBA", (w, h), bg)
    for layer in ir.layers:
        if isinstance(layer, StaticLayer):
            dial.alpha_composite(layer.image, (layer.x, layer.y))
    return dial


def _serialize_scene(ir: KlokFaceIR, w: int, h: int, bg: tuple[int, int, int, int]) -> dict:
    hands: list[dict] = []
    digits: list[dict] = []
    lists: list[dict] = []
    sweeps: list[dict] = []
    for layer in ir.layers:
        if isinstance(layer, RotationalMaskLayer):
            sweeps.append(
                {
                    "source": layer.source.value,
                    "x": layer.x,
                    "y": layer.y,
                    "px": layer.pivot_x,
                    "py": layer.pivot_y,
                    "max_value": layer.max_value,
                    "fg": _png_data_uri(layer.foreground),
                    "bg": _png_data_uri(layer.background),
                }
            )
        elif isinstance(layer, ImageListLayer) and layer.frames:
            lists.append(
                {
                    "source": layer.source.value,
                    "x": layer.x,
                    "y": layer.y,
                    "values_ranges": list(layer.values_ranges),
                    "frames": [_png_data_uri(f) for f in layer.frames],
                }
            )
        elif isinstance(layer, AnalogHandLayer):
            hands.append(
                {
                    "source": layer.source.value,
                    "cx": layer.center_x,
                    "cy": layer.center_y,
                    "px": layer.pivot_x,
                    "py": layer.pivot_y,
                    "src": _png_data_uri(layer.image),
                }
            )
        elif isinstance(layer, DigitalNumberLayer) and len(layer.digits) >= 10:
            digits.append(
                {
                    "source": layer.source.value,
                    "x": layer.x,
                    "y": layer.y,
                    "align": layer.align.value,
                    "max_digits": layer.max_digits,
                    "zero_pad": layer.zero_pad,
                    "spacing": layer.spacing,
                    "gw": layer.glyph_width,
                    "gh": layer.glyph_height,
                    "glyphs": [_png_data_uri(d) for d in layer.digits[:10]],
                    "suffix": _png_data_uri(layer.suffix_image) if layer.suffix_image is not None else None,
                    "suffix_w": layer.suffix_image.width if layer.suffix_image is not None else 0,
                }
            )
    return {
        "dial": _png_data_uri(_flatten_dial(ir, w, h, bg)),
        "sweeps": sweeps,
        "lists": lists,
        "hands": hands,
        "digits": digits,
    }


@register_exporter("web-standalone")
def export_web_standalone(
    active_ir: KlokFaceIR,
    aod_ir: Optional[KlokFaceIR],
    target: TargetDeviceProfile,
    out_dir: Path,
) -> ExportResult:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    w, h = target.width, target.height
    mockup = active_ir.mockup_image or render_ir_mockup(active_ir, target_shape_mask=target)
    mockup_path = out_dir / "mockup.png"
    mockup.save(mockup_path)

    aod_mockup_path: Optional[Path] = None
    has_aod = aod_ir is not None and target.aod_supported
    if has_aod and aod_ir is not None:
        aod_mock = aod_ir.mockup_image or render_ir_mockup(aod_ir, target_shape_mask=target)
        aod_mockup_path = out_dir / "mockup_aod.png"
        aod_mock.save(aod_mockup_path)

    payload = {
        "title": active_ir.title,
        "lang": active_ir.lang,
        "width": w,
        "height": h,
        "shape": "round" if target.is_round else "rect",
        "radius": target.corner_radius,
        "active": _serialize_scene(active_ir, w, h, active_ir.background_color),
        "aod": _serialize_scene(aod_ir, w, h, (0, 0, 0, 255)) if (has_aod and aod_ir is not None) else None,
    }
    safe_json = json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")
    esc_title = html.escape(f"{active_ir.title} — Klokfaces Live Watchface")

    doc = f"""<!doctype html>
<html lang="{html.escape(active_ir.lang)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{esc_title}</title>
<style>
  :root {{ color-scheme: dark; }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; height: 100%; background: #07080b; color: #eef2f7; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; display: grid; place-items: center; overflow: hidden; }}
  .bar {{ position: fixed; top: 14px; left: 50%; transform: translateX(-50%); display: flex; gap: 8px; padding: 6px 10px; border-radius: 999px; background: rgba(18,22,30,.78); border: 1px solid rgba(255,255,255,.12); backdrop-filter: blur(12px); z-index: 10; opacity: .88; }}
  .bar button {{ background: #1c2230; color: #dce4ef; border: 1px solid rgba(255,255,255,.12); border-radius: 999px; padding: 6px 12px; font-size: 12px; cursor: pointer; }}
  .bar button.active {{ background: #38bdf8; color: #05111b; border-color: #38bdf8; font-weight: 600; }}
  .bezel {{ padding: 14px; background: #11141a; box-shadow: 0 28px 90px rgba(0,0,0,.7), inset 0 1px 0 rgba(255,255,255,.08); transition: border-radius .25s ease; display: grid; place-items: center; }}
  canvas {{ display: block; width: min(82vmin, {w}px); height: auto; aspect-ratio: {w} / {h}; }}
</style>
</head>
<body>
<div class="bar">
  <button id="btnMode" class="active">Active</button>
  <button id="btnShape">{"Round" if target.is_round else "Rect"}</button>
  <button id="btnFull">Fullscreen</button>
</div>
<div class="bezel" id="bezel"><canvas id="cv" width="{w}" height="{h}"></canvas></div>
<script>
const DATA = {safe_json};
const cv = document.getElementById('cv');
const ctx = cv.getContext('2d');
const bezel = document.getElementById('bezel');
let isAod = false;
let isRound = DATA.shape === 'round';

function loadImg(src) {{
  return new Promise(resolve => {{
    const img = new Image();
    img.onload = () => resolve(img);
    img.src = src;
  }});
}}

async function hydrateScene(s) {{
  if (!s) return null;
  const dial = await loadImg(s.dial);
  const sweeps = await Promise.all((s.sweeps || []).map(async sw => ({{
    ...sw,
    fgImg: await loadImg(sw.fg),
    bgImg: await loadImg(sw.bg),
  }})));
  const lists = await Promise.all((s.lists || []).map(async l => ({{
    ...l,
    imgs: await Promise.all(l.frames.map(loadImg)),
  }})));
  const hands = await Promise.all(s.hands.map(async h => ({{ ...h, img: await loadImg(h.src) }})));
  const digits = await Promise.all(s.digits.map(async d => ({{
    ...d,
    imgs: await Promise.all(d.glyphs.map(loadImg)),
    sufImg: d.suffix ? await loadImg(d.suffix) : null,
  }})));
  return {{ dial, sweeps, lists, hands, digits }};
}}

function listValueFor(src, now) {{
  if (src === 'second') return Math.floor(now.getTime() / 83);
  if (src === 'hour') return now.getHours();
  if (src === 'day') return now.getDate();
  if (src === 'weekday') return now.getDay();
  if (src === 'month') return now.getMonth() + 1;
  return 0;
}}

function applyBezel() {{
  const r = isRound ? '50%' : `${{Math.round(DATA.radius * 0.85)}}px`;
  cv.style.borderRadius = r;
  bezel.style.borderRadius = isRound ? '50%' : `${{Math.round(DATA.radius * 0.85 + 14)}}px`;
  document.getElementById('btnShape').textContent = isRound ? 'Round' : 'Rect';
}}

function formatVal(src, now) {{
  const pad = n => String(n).padStart(2, '0');
  if (src === 'hour') return pad(now.getHours());
  if (src === 'minute') return pad(now.getMinutes());
  if (src === 'second') return pad(now.getSeconds());
  if (src === 'day') return pad(now.getDate());
  if (src === 'month') return pad(now.getMonth() + 1);
  if (src === 'battery') return '100';
  if (src === 'steps') return '8420';
  if (src === 'heart_rate') return '72';
  if (src === 'calories') return '410';
  if (src === 'weather_temp') return '21';
  return '00';
}}

function angleFor(src, now) {{
  const ms = now.getMilliseconds();
  const s = now.getSeconds() + ms / 1000;
  const m = now.getMinutes() + s / 60;
  const h = (now.getHours() % 12) + m / 60;
  if (src === 'hour') return (h * 30) * Math.PI / 180;
  if (src === 'minute') return (m * 6) * Math.PI / 180;
  if (src === 'second') return (s * 6) * Math.PI / 180;
  return 0;
}}

Promise.all([hydrateScene(DATA.active), hydrateScene(DATA.aod)]).then(([activeS, aodS]) => {{
  const btnMode = document.getElementById('btnMode');
  if (!aodS) btnMode.disabled = true;
  btnMode.onclick = () => {{
    if (!aodS) return;
    isAod = !isAod;
    btnMode.textContent = isAod ? 'OLED AOD' : 'Active';
    btnMode.classList.toggle('active', !isAod);
  }};
  document.getElementById('btnShape').onclick = () => {{ isRound = !isRound; applyBezel(); }};
  document.getElementById('btnFull').onclick = () => {{
    if (!document.fullscreenElement) document.documentElement.requestFullscreen?.();
    else document.exitFullscreen?.();
  }};
  applyBezel();

  function frame() {{
    const sc = (isAod && aodS) ? aodS : activeS;
    const now = new Date();
    ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.drawImage(sc.dial, 0, 0);

    for (const sw of sc.sweeps) {{
      ctx.drawImage(sw.bgImg, sw.x, sw.y);
      let frac = 0;
      if (sw.source === 'second') {{
        frac = ((now.getSeconds() + now.getMilliseconds() / 1000) / Math.max(1, sw.max_value)) % 1;
      }} else if (sw.source === 'minute') {{
        frac = ((now.getMinutes() + now.getSeconds() / 60) / Math.max(1, sw.max_value)) % 1;
      }} else if (sw.source === 'battery_pct') {{
        frac = 0.94;
      }} else {{
        frac = 0.5;
      }}
      if (frac > 0.001) {{
        const cx = sw.x + sw.px;
        const cy = sw.y + sw.py;
        const rad = Math.hypot(sw.fgImg.width, sw.fgImg.height);
        ctx.save();
        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.arc(cx, cy, rad, -Math.PI / 2, -Math.PI / 2 + frac * Math.PI * 2, false);
        ctx.closePath();
        ctx.clip();
        ctx.drawImage(sw.fgImg, sw.x, sw.y);
        ctx.restore();
      }}
    }}

    for (const l of sc.lists) {{
      if (!l.imgs.length) continue;
      const val = listValueFor(l.source, now);
      let idx = 0;
      if (l.source === 'second' || !l.values_ranges || l.values_ranges.length === 0) {{
        idx = ((val % l.imgs.length) + l.imgs.length) % l.imgs.length;
      }} else {{
        idx = l.imgs.length - 1;
        for (let i = 0; i < l.values_ranges.length; i++) {{
          if (val <= l.values_ranges[i]) {{
            idx = Math.min(i, l.imgs.length - 1);
            break;
          }}
        }}
      }}
      ctx.drawImage(l.imgs[idx], l.x, l.y);
    }}

    for (const d of sc.digits) {{
      let txt = formatVal(d.source, now);
      if (d.zero_pad && txt.length < d.max_digits) txt = txt.padStart(d.max_digits, '0');
      const totalW = txt.length * d.gw + Math.max(0, txt.length - 1) * d.spacing + (d.sufImg ? d.suffix_w : 0);
      let x = d.x;
      if (d.align === 'center') x -= totalW / 2;
      else if (d.align === 'right') x -= totalW;
      for (const ch of txt) {{
        const idx = ch.charCodeAt(0) - 48;
        if (idx >= 0 && idx <= 9) ctx.drawImage(d.imgs[idx], Math.round(x), d.y);
        x += d.gw + d.spacing;
      }}
      if (d.sufImg) ctx.drawImage(d.sufImg, Math.round(x - d.spacing), d.y);
    }}

    for (const h of sc.hands) {{
      ctx.save();
      ctx.translate(h.cx, h.cy);
      ctx.rotate(angleFor(h.source, now));
      ctx.drawImage(h.img, -h.px, -h.py);
      ctx.restore();
    }}
    requestAnimationFrame(frame);
  }}
  requestAnimationFrame(frame);
}});
</script>
</body>
</html>
"""
    html_path = out_dir / f"{active_ir.slug}_{active_ir.lang}_{target.id}.html"
    html_path.write_text(doc, encoding="utf-8")

    return ExportResult(
        face_slug=active_ir.slug,
        face_title=active_ir.title,
        lang=active_ir.lang,
        target_id=target.id,
        target_model=target.model,
        exporter="web-standalone",
        delivery_tier=target.delivery_tier,
        package_path=html_path,
        project_dir=out_dir,
        mockup_path=mockup_path,
        aod_mockup_path=aod_mockup_path,
        package_size_bytes=html_path.stat().st_size,
        notes=["Self-contained offline HTML5 Canvas watchface (Active + OLED AOD + Round/Rect toggle)"],
    )
