"""
Apple Watch Store-Free Sideload Exporter — Clockology (`.clock` ZIP-Plist Bundle).

Packages watchface layers into an open `.clock` archive (`watch.plist` + `thumb.png` +
layer PNGs) importable on iPhone via the Clockology app.
"""

from __future__ import annotations

import plistlib
import shutil
import uuid
import zipfile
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
from klokfaces.core.layout import render_ir_mockup
from klokfaces.exporters.base import ExportResult, register_exporter

_CLOCKOLOGY_DATA_TAG: dict[DataSource, tuple[str, str]] = {
    DataSource.HOUR: ("time", "HH"),
    DataSource.MINUTE: ("time", "mm"),
    DataSource.SECOND: ("time", "ss"),
    DataSource.DAY: ("date", "dd"),
    DataSource.MONTH: ("date", "MM"),
    DataSource.WEEKDAY: ("date", "EEE"),
    DataSource.BATTERY: ("device", "battery"),
    DataSource.STEPS: ("activity", "steps"),
    DataSource.HEART_RATE: ("health", "heartRate"),
    DataSource.CALORIES: ("activity", "energy"),
    DataSource.WEATHER_TEMP: ("weather", "temperature"),
}


def _dominant_glyph_hex(im: Image.Image) -> str:
    arr = np.asarray(im.convert("RGBA"))
    mask = arr[:, :, 3] > 64
    if not mask.any():
        return "#FFFFFF"
    rgb = np.median(arr[mask, :3], axis=0).astype(int)
    return f"#{int(rgb[0]):02X}{int(rgb[1]):02X}{int(rgb[2]):02X}"


@register_exporter("clockology")
def export_clockology(
    active_ir: KlokFaceIR,
    aod_ir: Optional[KlokFaceIR],
    target: TargetDeviceProfile,
    out_dir: Path,
) -> ExportResult:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    bundle_dir = out_dir / "clock_src"
    bundle_dir.mkdir(parents=True, exist_ok=True)

    w, h = target.width, target.height
    mockup = active_ir.mockup_image or render_ir_mockup(active_ir, target_shape_mask=target)
    mockup_path = out_dir / "mockup.png"
    mockup.save(mockup_path)
    mockup.resize(target.preview_size, Image.Resampling.LANCZOS).save(bundle_dir / "thumb.png")

    layers_plist: list[dict] = []

    for idx, layer in enumerate(active_ir.layers):
        lid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"klokfaces.{active_ir.slug}.{active_ir.lang}.{idx}"))
        if isinstance(layer, StaticLayer):
            fn = f"layer_{idx}.png"
            layer.image.save(bundle_dir / fn)
            layers_plist.append(
                {
                    "identifier": lid,
                    "name": layer.name,
                    "type": "image",
                    "filename": fn,
                    "hidden": False,
                    "alpha": 1.0,
                    "frame": {"x": layer.x, "y": layer.y, "width": layer.width, "height": layer.height},
                }
            )
        elif isinstance(layer, RotationalMaskLayer):
            fn = f"rmss_{idx}.png"
            layer.background.save(bundle_dir / fn)
            layers_plist.append(
                {
                    "identifier": lid,
                    "name": layer.name,
                    "type": "image",
                    "filename": fn,
                    "hidden": False,
                    "alpha": 1.0,
                    "frame": {
                        "x": layer.x,
                        "y": layer.y,
                        "width": layer.background.width,
                        "height": layer.background.height,
                    },
                }
            )
        elif isinstance(layer, AnalogHandLayer):
            fn = f"hand_{layer.source.value}_{idx}.png"
            layer.image.save(bundle_dir / fn)
            layers_plist.append(
                {
                    "identifier": lid,
                    "name": layer.name,
                    "type": "hand",
                    "handRole": layer.source.value,
                    "filename": fn,
                    "hidden": False,
                    "alpha": 1.0,
                    "center": {"x": layer.center_x, "y": layer.center_y},
                    "anchorPoint": {
                        "x": round(layer.pivot_x / max(1, layer.image.width), 4),
                        "y": round(layer.pivot_y / max(1, layer.image.height), 4),
                    },
                    "frame": {
                        "x": layer.center_x - layer.pivot_x,
                        "y": layer.center_y - layer.pivot_y,
                        "width": layer.image.width,
                        "height": layer.image.height,
                    },
                }
            )
        elif isinstance(layer, DigitalNumberLayer) and layer.digits:
            ltype, fmt = _CLOCKOLOGY_DATA_TAG.get(layer.source, ("text", "HH"))
            sample_glyph = layer.digits[min(8, len(layer.digits) - 1)]
            hex_col = _dominant_glyph_hex(sample_glyph)
            box_w = layer.glyph_width * layer.max_digits + (layer.suffix_image.width if layer.suffix_image else 0)
            if layer.align == TextAlign.CENTER:
                bx = layer.x - box_w // 2
                align_str = "center"
            elif layer.align == TextAlign.RIGHT:
                bx = layer.x - box_w
                align_str = "right"
            else:
                bx = layer.x
                align_str = "left"
            layers_plist.append(
                {
                    "identifier": lid,
                    "name": layer.name,
                    "type": ltype,
                    "format": fmt,
                    "fontName": "SFCompactRounded-Bold",
                    "fontSize": int(round(layer.glyph_height * 0.88)),
                    "textColor": hex_col,
                    "alignment": align_str,
                    "uppercase": True,
                    "hidden": False,
                    "alpha": 1.0,
                    "frame": {"x": bx, "y": layer.y, "width": box_w, "height": layer.glyph_height},
                }
            )
        elif isinstance(layer, ImageListLayer) and layer.frames:
            if layer.source == DataSource.WEEKDAY:
                hex_col = _dominant_glyph_hex(layer.frames[min(1, len(layer.frames) - 1)])
                layers_plist.append(
                    {
                        "identifier": lid,
                        "name": layer.name,
                        "type": "date",
                        "format": "EEE",
                        "locale": "tr_TR" if active_ir.lang == "tr" else "en_US",
                        "fontName": "SFCompactRounded-Bold",
                        "fontSize": int(round(layer.height * 0.80)),
                        "textColor": hex_col,
                        "alignment": "center",
                        "uppercase": True,
                        "hidden": False,
                        "alpha": 1.0,
                        "frame": {"x": layer.x, "y": layer.y, "width": layer.width, "height": layer.height},
                    }
                )
            elif layer.source in (DataSource.HOUR, DataSource.DAY, DataSource.SECOND):
                frame_names: list[str] = []
                for fi, fim in enumerate(layer.frames):
                    ffn = f"list_{idx}_f{fi}.png"
                    fim.save(bundle_dir / ffn)
                    frame_names.append(ffn)
                if layer.source == DataSource.SECOND:
                    def_idx = 0
                elif layer.source == DataSource.HOUR:
                    def_idx = 10 % len(frame_names)
                else:
                    def_idx = min(17, len(frame_names) - 1)
                entry = {
                    "identifier": lid,
                    "name": layer.name,
                    "type": "image",
                    "filename": frame_names[def_idx],
                    "dynamicSource": layer.source.value,
                    "frames": frame_names,
                    "valuesRanges": list(layer.values_ranges),
                    "hidden": False,
                    "alpha": 1.0,
                    "frame": {"x": layer.x, "y": layer.y, "width": layer.width, "height": layer.height},
                }
                if layer.source == DataSource.SECOND:
                    entry["fps"] = 12
                layers_plist.append(entry)
            else:
                fn = f"icon_{idx}.png"
                mid = min(len(layer.frames) - 1, len(layer.frames) // 2)
                layer.frames[mid].save(bundle_dir / fn)
                layers_plist.append(
                    {
                        "identifier": lid,
                        "name": layer.name,
                        "type": "image",
                        "filename": fn,
                        "hidden": False,
                        "alpha": 1.0,
                        "frame": {"x": layer.x, "y": layer.y, "width": layer.width, "height": layer.height},
                    }
                )

    bg_r, bg_g, bg_b, _ = active_ir.background_color
    plist_doc = {
        "version": "2.0",
        "title": active_ir.title if active_ir.lang == "en" else f"{active_ir.title} TR",
        "author": "Klokfaces",
        "deviceType": "AppleWatch",
        "thumbnail": "thumb.png",
        "screenSize": {"width": w, "height": h},
        "backgroundColor": f"#{bg_r:02X}{bg_g:02X}{bg_b:02X}",
        "layers": layers_plist,
    }
    with (bundle_dir / "watch.plist").open("wb") as fp:
        plistlib.dump(plist_doc, fp, fmt=plistlib.FMT_XML)

    clock_name = f"{active_ir.slug}_{active_ir.lang}_{target.id}.clock"
    clock_path = out_dir / clock_name
    with zipfile.ZipFile(clock_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(bundle_dir.iterdir()):
            if p.is_file():
                zf.write(p, p.name)

    return ExportResult(
        face_slug=active_ir.slug,
        face_title=active_ir.title,
        lang=active_ir.lang,
        target_id=target.id,
        target_model=target.model,
        exporter="clockology",
        delivery_tier=target.delivery_tier,
        package_path=clock_path,
        project_dir=bundle_dir,
        mockup_path=mockup_path,
        aod_mockup_path=None,
        package_size_bytes=clock_path.stat().st_size,
    )
