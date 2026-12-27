"""
WatchMaker Universal Direct Exporter (`watchmaker`, `.watch` ZIP Bundle).

Packages watchface assets into an open WatchMaker `.watch` archive (`watch.xml`,
`watch.meta`, `preview.jpg`, optional `preview_dim.jpg`, and `images/*.png`) using
WatchMaker's centered coordinate system and symmetrically center-padded analog hands.
Unlocks legacy Samsung Tizen watches (Galaxy Watch 1/2/3, Active 1/2, Gear S3) plus
no-ADB Wear OS and iOS WatchMaker direct import.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Optional
import xml.etree.ElementTree as ET
from xml.dom import minidom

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
from klokfaces.exporters.base import ExportResult, register_exporter, zip_directory

_WM_ROTATION_EXPR: dict[DataSource, str] = {
    DataSource.HOUR: "{drh}",
    DataSource.MINUTE: "{drm}",
    DataSource.SECOND: "{drs}",
}

_WM_TEXT_EXPR: dict[DataSource, str] = {
    DataSource.HOUR: "{dh23}",
    DataSource.MINUTE: "{dmz}",
    DataSource.SECOND: "{dsz}",
    DataSource.DAY: "{dd}",
    DataSource.MONTH: "{dn}",
    DataSource.WEEKDAY: "{dw}",
    DataSource.BATTERY: "{bl}",
    DataSource.STEPS: "{ssc}",
    DataSource.HEART_RATE: "{shr}",
    DataSource.CALORIES: "{skc}",
    DataSource.WEATHER_TEMP: "{wt}",
}

_WM_ALIGN: dict[TextAlign, str] = {
    TextAlign.LEFT: "left",
    TextAlign.CENTER: "center",
    TextAlign.RIGHT: "right",
}


def _dominant_glyph_hex(im: Image.Image) -> str:
    arr = np.asarray(im.convert("RGBA"))
    mask = arr[:, :, 3] > 64
    if not mask.any():
        return "#FFFFFF"
    rgb = np.median(arr[mask, :3], axis=0).astype(int)
    return f"#{int(rgb[0]):02X}{int(rgb[1]):02X}{int(rgb[2]):02X}"


def _pad_hand_centered(layer: AnalogHandLayer) -> Image.Image:
    """
    Symmetrically pad an analog hand RGBA image around `(pivot_x, pivot_y)` so its
    geometric center IS the rotation pivot (required by WatchMaker's rotation model).
    """
    hw = max(layer.pivot_x, layer.image.width - layer.pivot_x)
    hh = max(layer.pivot_y, layer.image.height - layer.pivot_y)
    canvas = Image.new("RGBA", (max(2, hw * 2), max(2, hh * 2)), (0, 0, 0, 0))
    canvas.alpha_composite(layer.image, (hw - layer.pivot_x, hh - layer.pivot_y))
    return canvas


def _pretty_xml(el: ET.Element) -> str:
    raw = ET.tostring(el, encoding="utf-8")
    return minidom.parseString(raw).toprettyxml(indent="  ", encoding="utf-8").decode("utf-8")


def _emit_wm_layers(
    root: ET.Element,
    ir: KlokFaceIR,
    images_dir: Path,
    w: int,
    h: int,
    display_mode: str,  # "b" (bright/active) | "d" (dim/AOD)
) -> None:
    half_w = w / 2.0
    half_h = h / 2.0

    for idx, layer in enumerate(ir.layers):
        tag = f"{display_mode}_{idx}"
        if isinstance(layer, StaticLayer):
            fn = f"{tag}.png"
            layer.image.save(images_dir / fn)
            cx = (layer.x + layer.width / 2.0) - half_w
            cy = (layer.y + layer.height / 2.0) - half_h
            ET.SubElement(
                root,
                "Layer",
                {
                    "type": "image",
                    "name": layer.name,
                    "path": f"images/{fn}",
                    "x": f"{cx:.1f}",
                    "y": f"{cy:.1f}",
                    "width": str(layer.width),
                    "height": str(layer.height),
                    "rotation": "0",
                    "opacity": "100",
                    "display": display_mode,
                },
            )
        elif isinstance(layer, RotationalMaskLayer):
            fn = f"{tag}_rmss.png"
            layer.background.save(images_dir / fn)
            cx = (layer.x + layer.background.width / 2.0) - half_w
            cy = (layer.y + layer.background.height / 2.0) - half_h
            ET.SubElement(
                root,
                "Layer",
                {
                    "type": "image",
                    "name": layer.name,
                    "path": f"images/{fn}",
                    "x": f"{cx:.1f}",
                    "y": f"{cy:.1f}",
                    "width": str(layer.background.width),
                    "height": str(layer.background.height),
                    "rotation": "0",
                    "opacity": "100",
                    "display": display_mode,
                },
            )
        elif isinstance(layer, AnalogHandLayer):
            rot_expr = _WM_ROTATION_EXPR.get(layer.source)
            if not rot_expr:
                continue
            padded = _pad_hand_centered(layer)
            fn = f"{tag}_hand_{layer.source.value}.png"
            padded.save(images_dir / fn)
            ET.SubElement(
                root,
                "Layer",
                {
                    "type": "image",
                    "name": layer.name,
                    "path": f"images/{fn}",
                    "x": f"{layer.center_x - half_w:.1f}",
                    "y": f"{layer.center_y - half_h:.1f}",
                    "width": str(padded.width),
                    "height": str(padded.height),
                    "rotation": rot_expr,
                    "opacity": "100",
                    "display": display_mode,
                },
            )
        elif isinstance(layer, DigitalNumberLayer) and layer.digits:
            sample = layer.digits[min(8, len(layer.digits) - 1)]
            col = _dominant_glyph_hex(sample)
            txt = _WM_TEXT_EXPR.get(layer.source, "{dh23}")
            box_w = layer.glyph_width * layer.max_digits
            if layer.align == TextAlign.LEFT:
                cx = layer.x + box_w / 2.0 - half_w
            elif layer.align == TextAlign.RIGHT:
                cx = layer.x - box_w / 2.0 - half_w
            else:
                cx = layer.x - half_w
            cy = layer.y + layer.glyph_height / 2.0 - half_h
            ET.SubElement(
                root,
                "Layer",
                {
                    "type": "text",
                    "name": layer.name,
                    "text": txt,
                    "x": f"{cx:.1f}",
                    "y": f"{cy:.1f}",
                    "size": str(max(10, int(round(layer.glyph_height * 0.92)))),
                    "color": col,
                    "align": _WM_ALIGN.get(layer.align, "left"),
                    "rotation": "0",
                    "opacity": "100",
                    "display": display_mode,
                },
            )
        elif isinstance(layer, ImageListLayer) and layer.frames:
            cx = (layer.x + layer.width / 2.0) - half_w
            cy = (layer.y + layer.height / 2.0) - half_h
            n_frames = len(layer.frames)
            if layer.source in (DataSource.HOUR, DataSource.DAY, DataSource.WEEKDAY, DataSource.SECOND):
                for fi, fim in enumerate(layer.frames):
                    fn = f"{tag}_f{fi}.png"
                    fim.save(images_dir / fn)
                    if layer.source == DataSource.SECOND:
                        op_expr = f"math.floor({{dss}} * 6) % {n_frames} == {fi} and 100 or 0"
                    elif layer.source == DataSource.HOUR:
                        if n_frames == 24:
                            op_expr = f"{{dh23}} == {fi} and 100 or 0"
                        else:
                            op_expr = f"{{dh}} % {n_frames} == {fi} and 100 or 0"
                    elif layer.source == DataSource.DAY:
                        if fi < len(layer.values_ranges):
                            lo = 1 if fi == 0 else layer.values_ranges[fi - 1] + 1
                            hi = layer.values_ranges[fi]
                            op_expr = f"({{dd}} >= {lo} and {{dd}} <= {hi}) and 100 or 0"
                        else:
                            op_expr = f"({{dd}} - 1) % {n_frames} == {fi} and 100 or 0"
                    else:
                        op_expr = f"{{ddw0}} == {fi} and 100 or 0"
                    ET.SubElement(
                        root,
                        "Layer",
                        {
                            "type": "image",
                            "name": f"{layer.name}_{fi}",
                            "path": f"images/{fn}",
                            "x": f"{cx:.1f}",
                            "y": f"{cy:.1f}",
                            "width": str(layer.width),
                            "height": str(layer.height),
                            "rotation": "0",
                            "opacity": op_expr,
                            "display": display_mode,
                        },
                    )
            else:
                fn = f"{tag}_frame0.png"
                layer.frames[0].save(images_dir / fn)
                ET.SubElement(
                    root,
                    "Layer",
                    {
                        "type": "image",
                        "name": layer.name,
                        "path": f"images/{fn}",
                        "x": f"{cx:.1f}",
                        "y": f"{cy:.1f}",
                        "width": str(layer.width),
                        "height": str(layer.height),
                        "rotation": "0",
                        "opacity": "100",
                        "display": display_mode,
                    },
                )


@register_exporter("watchmaker")
def export_watchmaker(
    active_ir: KlokFaceIR,
    aod_ir: Optional[KlokFaceIR],
    target: TargetDeviceProfile,
    out_dir: Path,
) -> ExportResult:
    if out_dir.exists():
        shutil.rmtree(out_dir)

    proj_dir = out_dir / "watch_src"
    images_dir = proj_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    w, h = target.width, target.height
    mockup = active_ir.mockup_image or render_ir_mockup(active_ir, target_shape_mask=target)
    mockup_path = out_dir / "mockup.png"
    mockup.save(mockup_path)
    mockup.convert("RGB").resize(target.preview_size, Image.Resampling.LANCZOS).save(
        proj_dir / "preview.jpg", "JPEG", quality=92
    )

    aod_mockup_path: Optional[Path] = None
    has_aod = aod_ir is not None and target.aod_supported
    if has_aod and aod_ir is not None:
        aod_mock = aod_ir.mockup_image or render_ir_mockup(aod_ir, target_shape_mask=target)
        aod_mockup_path = out_dir / "mockup_aod.png"
        aod_mock.save(aod_mockup_path)
        aod_mock.convert("RGB").resize(target.preview_size, Image.Resampling.LANCZOS).save(
            proj_dir / "preview_dim.jpg", "JPEG", quality=90
        )

    wm_shape = "round" if target.is_round else "square"
    root = ET.Element(
        "Watch",
        {
            "name": active_ir.title,
            "width": str(w),
            "height": str(h),
            "shape": wm_shape,
            "author": "Klokfaces",
            "version": "1.0",
        },
    )
    _emit_wm_layers(root, active_ir, images_dir, w, h, display_mode="b")
    if has_aod and aod_ir is not None:
        _emit_wm_layers(root, aod_ir, images_dir, w, h, display_mode="d")

    (proj_dir / "watch.xml").write_text(_pretty_xml(root), encoding="utf-8")

    meta = {
        "name": active_ir.title,
        "slug": active_ir.slug,
        "lang": active_ir.lang,
        "author": "Klokfaces",
        "shape": wm_shape,
        "width": w,
        "height": h,
        "has_aod": has_aod,
        "format": "watchmaker-watch",
    }
    (proj_dir / "watch.meta").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    watch_path = out_dir / f"{active_ir.slug}_{active_ir.lang}_{target.id}.watch"
    zip_directory(proj_dir, watch_path)

    guide = (
        f"# {active_ir.title} ({active_ir.lang.upper()}) — {target.model}\n\n"
        f"## Mağazasız Kurulum (WatchMaker `.watch`)\n"
        f"- `{watch_path.name}` dosyasını Android/iOS WatchMaker uygulamasına aktarın ve "
        f"Samsung Tizen (Galaxy Watch 1–3, Active 1–2, Gear S3) veya ADB'siz Wear OS saatine gönderin.\n"
    )
    (out_dir / "INSTALL.md").write_text(guide, encoding="utf-8")

    return ExportResult(
        face_slug=active_ir.slug,
        face_title=active_ir.title,
        lang=active_ir.lang,
        target_id=target.id,
        target_model=target.model,
        exporter="watchmaker",
        delivery_tier=target.delivery_tier,
        package_path=watch_path,
        project_dir=proj_dir,
        mockup_path=mockup_path,
        aod_mockup_path=aod_mockup_path,
        package_size_bytes=watch_path.stat().st_size,
        notes=[f"WatchMaker centered coords ({wm_shape} {w}x{h}, AOD={'yes' if has_aod else 'no'})"],
    )
