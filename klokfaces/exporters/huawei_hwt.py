"""
Huawei / Honor Store-Free Theme & Watchface Exporter (`huawei-hwt`).

Packages watchface layers into a standard `.hwt` archive containing `description.xml`,
`preview/` thumbnails, and a nested `com.huawei.watchface` ZIP bundle with
`watch_face_info.xml`, `watch_face_config.xml`, and `res/` (+ optional `aod/`) PNGs.
Supports Huawei Watch GT 2–5, Watch 3/4, Ultimate, Watch Fit 2–4, Band 7–10, and
Honor MagicWatch / Watch GS series with zero store account or publishing step.
"""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path
from typing import Optional
import xml.etree.ElementTree as ET
from xml.dom import minidom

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

_HWT_DIGITAL_DATA_TYPE: dict[DataSource, str] = {
    DataSource.HOUR: "data_hour",
    DataSource.MINUTE: "data_min",
    DataSource.SECOND: "data_sec",
    DataSource.DAY: "data_day",
    DataSource.MONTH: "data_month",
    DataSource.BATTERY: "data_battery",
    DataSource.STEPS: "data_steps",
    DataSource.HEART_RATE: "data_heart_rate",
    DataSource.CALORIES: "data_calories",
    DataSource.WEATHER_TEMP: "data_temp",
}

_HWT_LIST_DATA_TYPE: dict[DataSource, str] = {
    DataSource.HOUR: "data_hour",
    DataSource.DAY: "data_day",
    DataSource.SECOND: "data_sec",
    DataSource.WEEKDAY: "data_week",
    DataSource.WEATHER_TYPE: "data_weather",
    DataSource.BATTERY_PCT: "data_battery_level",
    DataSource.BATTERY: "data_battery_level",
    DataSource.STEPS_PCT: "data_steps_percent",
}

_HWT_HAND_DATA_TYPE: dict[DataSource, str] = {
    DataSource.HOUR: "HOUR",
    DataSource.MINUTE: "MINUTE",
    DataSource.SECOND: "SECOND",
}

_HWT_ALIGN: dict[TextAlign, str] = {
    TextAlign.LEFT: "LEFT",
    TextAlign.CENTER: "CENTER",
    TextAlign.RIGHT: "RIGHT",
}


def _pretty_xml(el: ET.Element) -> str:
    raw = ET.tostring(el, encoding="utf-8")
    return minidom.parseString(raw).toprettyxml(indent="  ", encoding="utf-8").decode("utf-8")


def _emit_hwt_widgets(
    parent_el: ET.Element,
    ir: KlokFaceIR,
    asset_dir: Path,
    res_prefix: str,
    widget_tag: str,
) -> None:
    for idx, layer in enumerate(ir.layers):
        base = f"{res_prefix}_{idx}"
        if isinstance(layer, StaticLayer):
            fn = f"{base}.png"
            layer.image.save(asset_dir / fn)
            ET.SubElement(
                parent_el,
                widget_tag,
                {
                    "type": "IMAGE",
                    "name": layer.name,
                    "x": str(layer.x),
                    "y": str(layer.y),
                    "width": str(layer.width),
                    "height": str(layer.height),
                    "res": f"{res_prefix}/{fn}",
                },
            )
        elif isinstance(layer, RotationalMaskLayer):
            fn = f"{base}_bg.png"
            layer.background.save(asset_dir / fn)
            ET.SubElement(
                parent_el,
                widget_tag,
                {
                    "type": "IMAGE",
                    "name": layer.name,
                    "x": str(layer.x),
                    "y": str(layer.y),
                    "width": str(layer.background.width),
                    "height": str(layer.background.height),
                    "res": f"{res_prefix}/{fn}",
                },
            )
        elif isinstance(layer, AnalogHandLayer):
            data_type = _HWT_HAND_DATA_TYPE.get(layer.source)
            if not data_type:
                continue
            fn = f"{base}_hand_{layer.source.value}.png"
            layer.image.save(asset_dir / fn)
            ET.SubElement(
                parent_el,
                widget_tag,
                {
                    "type": "SINGLEIMAGE",
                    "name": layer.name,
                    "data_type": data_type,
                    "res": f"{res_prefix}/{fn}",
                    "rotate_fixed_x": str(layer.center_x),
                    "rotate_fixed_y": str(layer.center_y),
                    "res_rotate_center_x": str(layer.pivot_x),
                    "res_rotate_center_y": str(layer.pivot_y),
                },
            )
        elif isinstance(layer, DigitalNumberLayer) and len(layer.digits) >= 10:
            data_type = _HWT_DIGITAL_DATA_TYPE.get(layer.source, "data_hour")
            digit_paths: list[str] = []
            for di in range(10):
                dfn = f"{base}_d{di}.png"
                layer.digits[di].save(asset_dir / dfn)
                digit_paths.append(f"{res_prefix}/{dfn}")
            attrs = {
                "type": "TEXTAREAWITHONEIMAGE",
                "name": layer.name,
                "data_type": data_type,
                "x": str(layer.x),
                "y": str(layer.y),
                "width": str(layer.glyph_width * layer.max_digits),
                "height": str(layer.glyph_height),
                "align": _HWT_ALIGN.get(layer.align, "LEFT"),
                "zero_pad": "true" if layer.zero_pad else "false",
                "digits": ",".join(digit_paths),
            }
            if layer.suffix_image is not None:
                ufn = f"{base}_unit.png"
                layer.suffix_image.save(asset_dir / ufn)
                attrs["unit_res"] = f"{res_prefix}/{ufn}"
            ET.SubElement(parent_el, widget_tag, attrs)
        elif isinstance(layer, ImageListLayer) and layer.frames:
            data_type = _HWT_LIST_DATA_TYPE.get(layer.source, "data_week")
            frame_paths: list[str] = []
            for fi, fr in enumerate(layer.frames):
                ffn = f"{base}_f{fi}.png"
                fr.save(asset_dir / ffn)
                frame_paths.append(f"{res_prefix}/{ffn}")
            if layer.source == DataSource.HOUR and len(layer.frames) == 12 and not layer.values_ranges:
                # Huawei data_hour spans 0..23; reuse the 12 saved PNGs for PM hours
                frame_paths = frame_paths + frame_paths
            if layer.source == DataSource.SECOND and len(layer.frames) >= 2:
                attrs = {
                    "type": "ANIMATION",
                    "name": layer.name,
                    "data_type": data_type,
                    "fps": "12",
                    "repeat": "true",
                    "x": str(layer.x),
                    "y": str(layer.y),
                    "width": str(layer.width),
                    "height": str(layer.height),
                    "frames": ",".join(frame_paths),
                }
            else:
                attrs = {
                    "type": "SELECTIMAGE",
                    "name": layer.name,
                    "data_type": data_type,
                    "x": str(layer.x),
                    "y": str(layer.y),
                    "width": str(layer.width),
                    "height": str(layer.height),
                    "frames": ",".join(frame_paths),
                }
                if layer.values_ranges:
                    attrs["values_ranges"] = ",".join(str(v) for v in layer.values_ranges)
            ET.SubElement(parent_el, widget_tag, attrs)


@register_exporter("huawei-hwt")
def export_huawei_hwt(
    active_ir: KlokFaceIR,
    aod_ir: Optional[KlokFaceIR],
    target: TargetDeviceProfile,
    out_dir: Path,
) -> ExportResult:
    if out_dir.exists():
        shutil.rmtree(out_dir)

    proj_dir = out_dir / "hwt_src"
    preview_dir = proj_dir / "preview"
    wf_stage = out_dir / "_wf_stage"
    res_dir = wf_stage / "res"
    aod_dir = wf_stage / "aod"
    preview_dir.mkdir(parents=True, exist_ok=True)
    res_dir.mkdir(parents=True, exist_ok=True)

    w, h = target.width, target.height
    mockup = active_ir.mockup_image or render_ir_mockup(active_ir, target_shape_mask=target)
    mockup_path = out_dir / "mockup.png"
    mockup.save(mockup_path)

    # Preview JPEGs for Huawei Theme / Health Watchface Manager
    mockup_rgb = mockup.convert("RGB")
    mockup_rgb.resize(target.preview_size, Image.Resampling.LANCZOS).save(
        preview_dir / "cover.jpg", "JPEG", quality=92
    )
    mockup_rgb.resize((120, 120), Image.Resampling.LANCZOS).save(
        preview_dir / "icon_small.jpg", "JPEG", quality=90
    )

    aod_mockup_path: Optional[Path] = None
    has_aod = aod_ir is not None and target.aod_supported
    if has_aod and aod_ir is not None:
        aod_dir.mkdir(parents=True, exist_ok=True)
        aod_mock = aod_ir.mockup_image or render_ir_mockup(aod_ir, target_shape_mask=target)
        aod_mockup_path = out_dir / "mockup_aod.png"
        aod_mock.save(aod_mockup_path)

    # 1. description.xml (outer .hwt descriptor)
    desc = ET.Element("HwTheme")
    ET.SubElement(desc, "title").text = active_ir.title
    ET.SubElement(desc, "title-cn").text = active_ir.title
    ET.SubElement(desc, "author").text = "Klokfaces"
    ET.SubElement(desc, "designer").text = "Klokfaces"
    ET.SubElement(desc, "screen").text = f"{w}x{h}"
    ET.SubElement(desc, "font").text = "Default"
    ET.SubElement(desc, "version").text = "1.0.0"
    ET.SubElement(desc, "briefInfo").text = (
        f"Klokfaces store-free watchface package for {target.model} ({active_ir.lang.upper()})."
    )
    (proj_dir / "description.xml").write_text(_pretty_xml(desc), encoding="utf-8")

    # 2. Nested com.huawei.watchface archive
    info_el = ET.Element(
        "WatchFaceInfo",
        {
            "title": active_ir.title,
            "width": str(w),
            "height": str(h),
            "aod": "true" if has_aod else "false",
            "version": "1.0.0",
        },
    )
    (wf_stage / "watch_face_info.xml").write_text(_pretty_xml(info_el), encoding="utf-8")

    cfg_el = ET.Element(
        "WatchFaceConfig",
        {
            "width": str(w),
            "height": str(h),
            "shape": target.shape,
            "lang": active_ir.lang,
        },
    )
    _emit_hwt_widgets(cfg_el, active_ir, res_dir, "res", "Widget")
    if has_aod and aod_ir is not None:
        _emit_hwt_widgets(cfg_el, aod_ir, aod_dir, "aod", "AodWidget")
    (wf_stage / "watch_face_config.xml").write_text(_pretty_xml(cfg_el), encoding="utf-8")

    nested_wf = proj_dir / "com.huawei.watchface"
    zip_directory(wf_stage, nested_wf)
    shutil.rmtree(wf_stage)

    # 3. Outer .hwt archive (com.huawei.watchface kept cleanly inside)
    hwt_path = out_dir / f"{active_ir.slug}_{active_ir.lang}_{target.id}.hwt"
    with zipfile.ZipFile(hwt_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(proj_dir.rglob("*")):
            if file_path.is_file():
                arcname = file_path.relative_to(proj_dir).as_posix()
                compress = zipfile.ZIP_STORED if arcname == "com.huawei.watchface" else zipfile.ZIP_DEFLATED
                zf.write(file_path, arcname, compress_type=compress)

    guide = (
        f"# {active_ir.title} ({active_ir.lang.upper()}) — {target.model}\n\n"
        f"## Mağazasız Kurulum (Huawei / Honor `.hwt`)\n"
        f"- `{hwt_path.name}` dosyasını telefona aktarıp Gadgetbridge / Huawei Health Beta "
        f"veya Honor / Huawei tema aracıyla doğrudan saate yükleyin.\n"
        f"- Paket içinde `description.xml`, `preview/cover.jpg`, `preview/icon_small.jpg` ve "
        f"gömülü `com.huawei.watchface` arşivi bulunur.\n"
    )
    (out_dir / "INSTALL.md").write_text(guide, encoding="utf-8")

    return ExportResult(
        face_slug=active_ir.slug,
        face_title=active_ir.title,
        lang=active_ir.lang,
        target_id=target.id,
        target_model=target.model,
        exporter="huawei-hwt",
        delivery_tier=target.delivery_tier,
        package_path=hwt_path,
        project_dir=proj_dir,
        mockup_path=mockup_path,
        aod_mockup_path=aod_mockup_path,
        package_size_bytes=hwt_path.stat().st_size,
        notes=[f"Nested com.huawei.watchface ({w}x{h}, AOD={'yes' if has_aod else 'no'})"],
    )
