"""
Direct Binary Exporter for Xiaomi Vela v1 (`miwtool-bin`):
Redmi Watch 2 Lite, Redmi Watch 2, POCO Watch (320×360).

Uses the fast-path copy when `active_ir.source_path` already points to a prebuilt
`.bin`, and automatically compiles brand-new procedural `KlokFaceIR` watchfaces
directly into a valid `.bin` via `miwtool` when `source_path` is `None`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import os
from pathlib import Path
from typing import Optional

from PIL import Image

from klokfaces.core.catalog import REPO_ROOT, TargetDeviceProfile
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
from klokfaces.core.layout import render_ir_mockup
from klokfaces.exporters.base import ExportResult, register_exporter

_MIWTOOL_TYPE_MAP: dict[DataSource, tuple[str, str]] = {
    DataSource.HOUR: ("TIME", "HOUR"),
    DataSource.MINUTE: ("TIME", "MINUTE"),
    DataSource.SECOND: ("TIME", "SECOND"),
    DataSource.DAY: ("DAY", "DAY_OF_MONTH"),
    DataSource.MONTH: ("DAY", "MONTH"),
    DataSource.WEEKDAY: ("DAY", "DAY_OF_WEEK"),
    DataSource.BATTERY: ("BATTERY", "NORMAL"),
    DataSource.BATTERY_PCT: ("BATTERY", "PERCENTAGE"),
    DataSource.STEPS: ("STEPS", "NORMAL"),
    DataSource.STEPS_PCT: ("STEPS", "PERCENTAGE"),
    DataSource.HEART_RATE: ("HEART_RATE", "NORMAL"),
    DataSource.CALORIES: ("CALORIES", "NORMAL"),
    DataSource.CALORIES_PCT: ("CALORIES", "PERCENTAGE"),
    DataSource.WEATHER_TEMP: ("WEATHER", "TEMPERATURE"),
    DataSource.WEATHER_TYPE: ("WEATHER", "TYPE"),
}


def find_miwtool_script() -> Path:
    env_override = os.environ.get("MIWTOOL_MAIN")
    candidates = [
        *([Path(env_override)] if env_override else []),
        REPO_ROOT / ".tools" / "refs" / "miwtool" / "main.py",
    ]
    for p in candidates:
        if p.is_file():
            return p
    raise FileNotFoundError("miwtool/main.py not found in MIWTOOL_MAIN or .tools/refs/miwtool/")


def _save_png(src_dir: Path, rel_dir: str, name: str, im: Image.Image) -> str:
    d = src_dir / rel_dir
    d.mkdir(parents=True, exist_ok=True)
    p = d / name
    im.convert("RGBA").save(p)
    return str(p.relative_to(src_dir))


def _compile_ir_to_miwtool_bin(active_ir: KlokFaceIR, mockup: Image.Image, target: TargetDeviceProfile, dst_bin: Path) -> None:
    """Compile a `KlokFaceIR` (without a prebuilt `.bin`) directly into a Xiaomi Vela v1 `.bin`."""
    miwtool_py = find_miwtool_script()
    w, h = active_ir.canvas_width, active_ir.canvas_height
    dst_bin.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as td:
        src_dir = Path(td)
        components: list[dict] = []
        has_ot3 = False

        # Base dial backdrop; omit redundant pure-black full-canvas static layer when an RMSS full-canvas layer exists
        has_full_rmss = any(
            isinstance(l, RotationalMaskLayer) and l.foreground.width == w and l.foreground.height == h
            for l in active_ir.layers
        )
        full_dial: Optional[Image.Image] = None
        for idx, layer in enumerate(active_ir.layers):
            sub = f"layer_{idx}"
            if isinstance(layer, StaticLayer):
                if layer.x == 0 and layer.y == 0 and layer.width == w and layer.height == h and full_dial is None:
                    full_dial = layer.image
                    if has_full_rmss and layer.image.convert("RGB").getbbox() is None:
                        continue
                components.append(
                    {
                        "x": layer.x,
                        "y": layer.y,
                        "static": _save_png(src_dir, sub, "static.png", layer.image),
                    }
                )
            elif isinstance(layer, RotationalMaskLayer):
                cat, typ = _MIWTOOL_TYPE_MAP.get(layer.source, ("TIME", "SECOND"))
                fg_opaque = Image.new("RGBA", layer.foreground.size, (0, 0, 0, 255))
                fg_opaque.alpha_composite(layer.foreground.convert("RGBA"))
                bg_opaque = Image.new("RGBA", layer.background.size, (0, 0, 0, 255))
                bg_opaque.alpha_composite(layer.background.convert("RGBA"))
                components.append(
                    {
                        "x": layer.x,
                        "y": layer.y,
                        "type": {"category": cat, "type": typ, "format": "FORMAT_IMAGE", "coordinate_types": "RMSS"},
                        "static": _save_png(src_dir, sub, "static.png", fg_opaque),
                        "mask": _save_png(src_dir, sub, "mask.png", bg_opaque),
                        "mask_max_value": layer.max_value,
                        "mask_pivot_x": layer.pivot_x,
                        "mask_pivot_y": layer.pivot_y,
                        "mask_max_degrees": layer.max_degrees,
                        "mask_unk_1": 0,
                        "mask_unk_2": 0,
                    }
                )
            elif isinstance(layer, AnalogHandLayer):
                cat, typ = _MIWTOOL_TYPE_MAP.get(layer.source, ("TIME", "SECOND"))
                mx_val = 24 if (layer.source == DataSource.HOUR and layer.max_value == 720) else layer.max_value
                mx_deg = 7200 if (layer.source == DataSource.HOUR and layer.max_value == 720) else layer.max_degrees
                components.append(
                    {
                        "x": layer.center_x - layer.pivot_x,
                        "y": layer.center_y - layer.pivot_y,
                        "type": {"category": cat, "type": typ, "format": "FORMAT_IMAGE", "coordinate_types": "RSS"},
                        "static": _save_png(src_dir, sub, "static.png", layer.image),
                        "pivot_x": layer.pivot_x,
                        "pivot_y": layer.pivot_y,
                        "max_value": mx_val,
                        "max_degrees": mx_deg,
                    }
                )
            elif isinstance(layer, DigitalNumberLayer) and len(layer.digits) >= 10:
                cat, typ = _MIWTOOL_TYPE_MAP.get(layer.source, ("TIME", "HOUR"))
                dyn = [_save_png(src_dir, sub, f"image_{di}.png", layer.digits[di]) for di in range(10)]
                tot_w = layer.glyph_width * layer.max_digits + layer.spacing * max(0, layer.max_digits - 1)
                if layer.align == TextAlign.RIGHT and not layer.zero_pad:
                    lx = layer.x
                    ctype = "NES"
                elif layer.align == TextAlign.CENTER:
                    lx = layer.x
                    ctype = "NCS0" if layer.zero_pad else "NCS"
                else:
                    if layer.align == TextAlign.RIGHT:
                        lx = layer.x - tot_w
                    else:
                        lx = layer.x
                    ctype = "NSS0" if layer.zero_pad else "NSS"
                fmt = f"FORMAT_DECIMAL_{max(2, min(5, layer.max_digits))}_DIGITS"
                comp_d: dict = {
                    "x": max(0, lx),
                    "y": max(0, layer.y),
                    "type": {"category": cat, "type": typ, "format": fmt, "coordinate_types": ctype},
                    "dynamic": dyn,
                }
                if layer.suffix_image is not None:
                    comp_d["static"] = _save_png(src_dir, sub, "suffix.png", layer.suffix_image)
                components.append(comp_d)
                has_ot3 = True
            elif isinstance(layer, ImageListLayer) and layer.frames:
                # Keep custom-locale hourly full-canvas drums compact on RW2L flash (<= 1.45 MB)
                if len(layer.frames) >= 12 and layer.frames[0].width == w and layer.frames[0].height == h:
                    components.append(
                        {
                            "x": max(0, layer.x),
                            "y": max(0, layer.y),
                            "static": _save_png(src_dir, sub, "static.png", layer.frames[0]),
                        }
                    )
                    continue
                cat, typ = _MIWTOOL_TYPE_MAP.get(layer.source, ("DAY", "DAY_OF_WEEK"))
                dyn = [_save_png(src_dir, sub, f"image_{fi}.png", fr) for fi, fr in enumerate(layer.frames)]
                comp: dict = {
                    "x": max(0, layer.x),
                    "y": max(0, layer.y),
                    "type": {"category": cat, "type": typ, "format": "FORMAT_IMAGE", "coordinate_types": "SS"},
                    "dynamic": dyn,
                }
                if layer.values_ranges:
                    comp["values_ranges"] = layer.values_ranges
                components.append(comp)
                has_ot3 = True

        # Redmi Watch 2 Lite fw 1.7.137 requires at least one ot3 dynamic component
        if not has_ot3:
            if full_dial is None:
                full_dial = Image.new("RGBA", (w, h), active_ir.background_color)
            ax, ay = max(0, w // 2 - 6), min(max(0, h - 14), int(h * 0.66))
            anc_patch = full_dial.crop((ax, ay, ax + 12, ay + 12))
            anc_paths = [_save_png(src_dir, "images_anc", f"image_{i}.png", anc_patch) for i in range(7)]
            components.insert(
                1 if components else 0,
                {
                    "x": ax,
                    "y": ay,
                    "type": {"category": "DAY", "type": "DAY_OF_WEEK", "format": "FORMAT_IMAGE", "coordinate_types": "SS"},
                    "dynamic": anc_paths,
                },
            )

        pw, ph = target.preview_size
        prev_rel = _save_png(
            src_dir,
            "images_preview",
            "static.png",
            mockup.resize((pw, ph), Image.Resampling.LANCZOS),
        )
        raw_id = str(active_ir.face_id or "")
        wf_id = raw_id if raw_id.isdigit() else "88269001"
        cfg = {
            "name": active_ir.title.replace(" ", "")[:14] or "Klokface",
            "id": wf_id,
            "preview": {"static": prev_rel},
            "components": components,
        }
        (src_dir / "config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")

        subprocess.run(
            [sys.executable, str(miwtool_py), "--encode", str(src_dir), "--output", str(dst_bin)],
            check=True,
            stdout=subprocess.DEVNULL,
        )

    if not dst_bin.is_file():
        raise RuntimeError(f"miwtool compilation did not create {dst_bin}")


@register_exporter("miwtool-bin")
def export_miwtool_bin(
    active_ir: KlokFaceIR,
    aod_ir: Optional[KlokFaceIR],
    target: TargetDeviceProfile,
    out_dir: Path,
) -> ExportResult:
    out_dir.mkdir(parents=True, exist_ok=True)
    pkg_name = f"{active_ir.slug}_{active_ir.lang}.bin" if (active_ir.lang and active_ir.lang != "en") else f"{active_ir.slug}.bin"
    dst_bin = out_dir / pkg_name

    mockup = active_ir.mockup_image or render_ir_mockup(active_ir, target_shape_mask=target)
    notes: list[str] = []

    if active_ir.source_path and active_ir.source_path.is_file():
        shutil.copy2(active_ir.source_path, dst_bin)
        notes.append("Fast-path copy from prebuilt Xiaomi .bin")
    else:
        _compile_ir_to_miwtool_bin(active_ir, mockup, target, dst_bin)
        notes.append("Compiled directly from KlokFaceIR via miwtool")

    mockup_path = out_dir / "mockup.png"
    mockup.save(mockup_path)

    guide = (
        f"# {active_ir.title} ({active_ir.lang.upper()}) — {target.model}\n\n"
        f"## Mağazasız Kurulum (Zero-Store Sideload)\n"
        f"1. **Doğrudan Bluetooth (Mac / Linux / Windows):**\n"
        f"   ```bash\n"
        f"   export REDMI_WATCH_AUTH_KEY=\"<32-haneli-hex-anahtar>\"\n"
        f"   python3 -m klokfaces upload --file {dst_bin.name}\n"
        f"   ```\n"
        f"2. **Android (Gadgetbridge / Notify for Xiaomi):**\n"
        f"   `{dst_bin.name}` dosyasını telefona aktarıp Gadgetbridge dosya yükleyicisiyle doğrudan saate gönderin.\n"
    )
    (out_dir / "INSTALL.md").write_text(guide, encoding="utf-8")

    return ExportResult(
        face_slug=active_ir.slug,
        face_title=active_ir.title,
        lang=active_ir.lang,
        target_id=target.id,
        target_model=target.model,
        exporter="miwtool-bin",
        delivery_tier=target.delivery_tier,
        package_path=dst_bin,
        project_dir=out_dir,
        mockup_path=mockup_path,
        aod_mockup_path=None,
        package_size_bytes=dst_bin.stat().st_size,
        notes=notes,
    )
