"""
EasyFace / Mi Create (`.fprj`) Multi-Device Exporter for Xiaomi HyperOS & Vela Gen2.

Schema verified verbatim against `ooflet/Mi-Create` (`src/utils/project.py`,
`src/data/devices.json`, `src/data/sources.json`, and `src/data/fprj/propertiesFprj.json`).
Covers 20+ Xiaomi / Redmi / Smart Band models with Active + burn-in-safe AOD sub-projects.
"""

from __future__ import annotations

import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Optional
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

# Verbatim `id_fprj` data source mapping from `ooflet/Mi-Create/src/data/sources.json`
_FPRJ_GEN2_SOURCES: dict[DataSource, str] = {
    DataSource.HOUR: "0811",
    DataSource.MINUTE: "1011",
    DataSource.SECOND: "1811",
    DataSource.DAY: "1812",
    DataSource.MONTH: "1012",
    DataSource.WEEKDAY: "2012",
    DataSource.BATTERY: "0841",
    DataSource.BATTERY_PCT: "0841",
    DataSource.STEPS: "0821",
    DataSource.STEPS_PCT: "1021",
    DataSource.HEART_RATE: "0822",
    DataSource.CALORIES: "0823",
    DataSource.CALORIES_PCT: "1023",
    DataSource.WEATHER_TEMP: "2031",
    DataSource.WEATHER_TYPE: "3031",
}

_FPRJ_ALIGN: dict[TextAlign, str] = {
    TextAlign.LEFT: "0",
    TextAlign.CENTER: "1",
    TextAlign.RIGHT: "2",
}


def _write_scene_fprj(
    ir: KlokFaceIR,
    target: TargetDeviceProfile,
    proj_dir: Path,
    proj_name: str,
    device_type: str,
    aod: bool = False,
) -> Path:
    img_dir = proj_dir / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    if not aod:
        (proj_dir / "output").mkdir(parents=True, exist_ok=True)

    mockup = ir.mockup_image or render_ir_mockup(ir, target_shape_mask=target)
    mockup.save(proj_dir / ("mockup_aod.png" if aod else "mockup.png"))
    mockup.resize(target.preview_size, Image.Resampling.LANCZOS).save(img_dir / "preview.png")

    root = ET.Element("FaceProject", {"DeviceType": device_type, "Id": ir.face_id or "88261900"})
    screen = ET.SubElement(
        root,
        "Screen",
        {"Title": ir.title, "Bitmap": "preview.png"},
    )

    analog_hands: dict[DataSource, AnalogHandLayer] = {}

    for idx, layer in enumerate(ir.layers):
        wname = f"w_{idx}_{layer.name}"
        if isinstance(layer, StaticLayer):
            fn = f"static_{idx}.png"
            layer.image.save(img_dir / fn)
            ET.SubElement(
                screen,
                "Widget",
                {
                    "Shape": "30",
                    "Name": wname,
                    "Bitmap": fn,
                    "X": str(layer.x),
                    "Y": str(layer.y),
                    "Width": str(layer.width),
                    "Height": str(layer.height),
                    "Alpha": "255",
                    "Visible_Src": "0",
                },
            )
        elif isinstance(layer, RotationalMaskLayer):
            fn = f"rmss_bg_{idx}.png"
            layer.background.save(img_dir / fn)
            ET.SubElement(
                screen,
                "Widget",
                {
                    "Shape": "30",
                    "Name": wname,
                    "Bitmap": fn,
                    "X": str(layer.x),
                    "Y": str(layer.y),
                    "Width": str(layer.background.width),
                    "Height": str(layer.background.height),
                    "Alpha": "255",
                    "Visible_Src": "0",
                },
            )
        elif isinstance(layer, AnalogHandLayer):
            analog_hands[layer.source] = layer
        elif isinstance(layer, DigitalNumberLayer) and len(layer.digits) >= 10:
            src_code = _FPRJ_GEN2_SOURCES.get(layer.source, "0")
            dfiles: list[str] = []
            for di in range(10):
                dfn = f"num_{idx}_{di}.png"
                layer.digits[di].save(img_dir / dfn)
                dfiles.append(dfn)
            ET.SubElement(
                screen,
                "Widget",
                {
                    "Shape": "32",
                    "Name": wname,
                    "BitmapList": "|".join(dfiles),
                    "X": str(layer.x),
                    "Y": str(layer.y),
                    "Width": str(layer.glyph_width * layer.max_digits),
                    "Height": str(layer.glyph_height),
                    "Alpha": "255",
                    "Visible_Src": "0",
                    "Digits": str(layer.max_digits),
                    "Alignment": _FPRJ_ALIGN[layer.align],
                    "Value_Src": src_code,
                    "Spacing": str(layer.spacing),
                    "Blanking": "0" if layer.zero_pad else "1",
                },
            )
            if layer.suffix_image is not None:
                sfn = f"num_{idx}_suffix.png"
                layer.suffix_image.save(img_dir / sfn)
                if layer.align == TextAlign.RIGHT:
                    sx = layer.x + 2
                elif layer.align == TextAlign.CENTER:
                    sx = layer.x + (layer.glyph_width * layer.max_digits) // 2 + 2
                else:
                    sx = layer.x + layer.glyph_width * layer.max_digits + 1
                ET.SubElement(
                    screen,
                    "Widget",
                    {
                        "Shape": "30",
                        "Name": f"{wname}_unit",
                        "Bitmap": sfn,
                        "X": str(sx),
                        "Y": str(layer.y),
                        "Width": str(layer.suffix_image.width),
                        "Height": str(layer.suffix_image.height),
                        "Alpha": "255",
                        "Visible_Src": "0",
                    },
                )
        elif isinstance(layer, ImageListLayer) and layer.frames:
            src_code = _FPRJ_GEN2_SOURCES.get(layer.source, "0")
            entries: list[str] = []
            saved_fnames: list[str] = []
            for fi, fim in enumerate(layer.frames):
                ffn = f"list_{idx}_{fi}.png"
                fim.save(img_dir / ffn)
                saved_fnames.append(ffn)
                idx_val = layer.values_ranges[fi] if fi < len(layer.values_ranges) else fi
                entries.append(f"({idx_val}):{ffn}")
            if layer.source == DataSource.HOUR and len(saved_fnames) == 12 and not layer.values_ranges:
                # HyperOS 0811 spans 0..23; reuse the 12 saved PNGs cleanly for PM hours
                for pm_i, ffn in enumerate(saved_fnames):
                    entries.append(f"({12 + pm_i}):{ffn}")
            elif layer.source == DataSource.SECOND and len(saved_fnames) >= 2 and not layer.values_ranges:
                # HyperOS 1811 spans 0..59; loop saved frames continuously across all 60 seconds
                entries = [f"({s}):{saved_fnames[s % len(saved_fnames)]}" for s in range(60)]
            ET.SubElement(
                screen,
                "Widget",
                {
                    "Shape": "31",
                    "Name": wname,
                    "BitmapList": "|".join(entries),
                    "X": str(layer.x),
                    "Y": str(layer.y),
                    "Width": str(layer.width),
                    "Height": str(layer.height),
                    "Alpha": "255",
                    "Alignment": "0",
                    "DefaultIndex": "0",
                    "Index_Src": src_code,
                    "Value_Src": "0",
                    "Spacing": "0",
                    "Blanking": "0",
                    "Visible_Src": "0",
                },
            )

    if analog_hands:
        # Mi-Create Shape="27" centers rotation at (X + Width/2, Y + Height/2)
        ref_hand = next(iter(analog_hands.values()))
        ax = ref_hand.center_x - target.width // 2
        ay = ref_hand.center_y - target.height // 2
        attrs = {
            "Shape": "27",
            "Name": "analog_clock",
            "X": str(ax),
            "Y": str(ay),
            "Width": str(target.width),
            "Height": str(target.height),
            "Alpha": "255",
            "Visible_Src": "0",
            "HourHandCorrection_En": "1",
            "MinuteHandCorrection_En": "0",
            "Background_ImageName": "",
            "BgImage_rotate_xc": "0",
            "BgImage_rotate_yc": "0",
            "HourHand_ImageName": "",
            "HourImage_rotate_xc": "0",
            "HourImage_rotate_yc": "0",
            "MinuteHand_Image": "",
            "MinuteImage_rotate_xc": "0",
            "MinuteImage_rotate_yc": "0",
            "SecondHand_Image": "",
            "SecondImage_rotate_xc": "0",
            "SecondImage_rotate_yc": "0",
        }
        if DataSource.HOUR in analog_hands:
            h = analog_hands[DataSource.HOUR]
            h.image.save(img_dir / "hand_hour.png")
            attrs.update({"HourHand_ImageName": "hand_hour.png", "HourImage_rotate_xc": str(h.pivot_x), "HourImage_rotate_yc": str(h.pivot_y)})
        if DataSource.MINUTE in analog_hands:
            m = analog_hands[DataSource.MINUTE]
            m.image.save(img_dir / "hand_minute.png")
            attrs.update({"MinuteHand_Image": "hand_minute.png", "MinuteImage_rotate_xc": str(m.pivot_x), "MinuteImage_rotate_yc": str(m.pivot_y)})
        if not aod and DataSource.SECOND in analog_hands:
            s = analog_hands[DataSource.SECOND]
            s.image.save(img_dir / "hand_second.png")
            attrs.update({"SecondHand_Image": "hand_second.png", "SecondImage_rotate_xc": str(s.pivot_x), "SecondImage_rotate_yc": str(s.pivot_y)})
        ET.SubElement(screen, "Widget", attrs)

    raw_xml = ET.tostring(root, encoding="utf-8")
    pretty_xml = minidom.parseString(raw_xml).toprettyxml(indent="  ", encoding="utf-8").decode("utf-8")
    fprj_path = proj_dir / f"{proj_name}.fprj"
    fprj_path.write_text(pretty_xml, encoding="utf-8")
    validate_fprj_file(fprj_path, device_type)
    return fprj_path


def validate_fprj_file(fprj_path: Path, expected_device_type: str) -> None:
    """Verify `.fprj` XML integrity and confirm every referenced sprite exists in `images/`."""
    tree = ET.parse(fprj_path)
    root = tree.getroot()
    if root.tag != "FaceProject":
        raise ValueError(f"Expected <FaceProject> root in {fprj_path}, got {root.tag}")
    if root.attrib.get("DeviceType") != expected_device_type:
        raise ValueError(f"DeviceType mismatch in {fprj_path}: {root.attrib.get('DeviceType')} != {expected_device_type}")
    img_dir = fprj_path.parent / "images"
    screen = root.find("Screen")
    if screen is None or not (img_dir / screen.attrib["Bitmap"]).is_file():
        raise ValueError(f"Missing Screen preview bitmap in {fprj_path}")
    for w in screen.findall("Widget"):
        shape = w.attrib.get("Shape")
        if shape == "30":
            bm = w.attrib.get("Bitmap", "")
            if not bm or not (img_dir / bm).is_file():
                raise ValueError(f"Missing Shape=30 bitmap {bm!r} in {fprj_path}")
        elif shape == "27":
            for k in ("HourHand_ImageName", "MinuteHand_Image", "SecondHand_Image"):
                fn = w.attrib.get(k, "")
                if fn and not (img_dir / fn).is_file():
                    raise ValueError(f"Missing analog hand bitmap {fn!r} in {fprj_path}")
        elif shape in ("31", "32"):
            bml = w.attrib.get("BitmapList", "")
            for item in bml.split("|"):
                if not item:
                    continue
                fn = item.split(":", 1)[-1]
                if not (img_dir / fn).is_file():
                    raise ValueError(f"Missing BitmapList entry {fn!r} in {fprj_path}")


@register_exporter("easyface-fprj")
def export_easyface_fprj(
    active_ir: KlokFaceIR,
    aod_ir: Optional[KlokFaceIR],
    target: TargetDeviceProfile,
    out_dir: Path,
) -> ExportResult:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    proj_slug = f"{active_ir.slug}_{active_ir.lang}_{target.id.replace('-', '_')}"
    proj_dir = out_dir / proj_slug
    proj_dir.mkdir(parents=True, exist_ok=True)

    device_type = str(target.exporter_params.get("device_type", "365"))
    _write_scene_fprj(active_ir, target, proj_dir, proj_slug, device_type=device_type, aod=False)

    aod_mockup_path: Optional[Path] = None
    if aod_ir is not None and target.aod_supported:
        aod_dir = proj_dir / "AOD"
        _write_scene_fprj(aod_ir, target, aod_dir, f"{proj_slug}_aod", device_type=device_type, aod=True)
        aod_mockup_path = aod_dir / "mockup_aod.png"

    zip_path = out_dir / f"{proj_slug}.fprj.zip"
    zip_directory(proj_dir, zip_path)

    return ExportResult(
        face_slug=active_ir.slug,
        face_title=active_ir.title,
        lang=active_ir.lang,
        target_id=target.id,
        target_model=target.model,
        exporter="easyface-fprj",
        delivery_tier=target.delivery_tier,
        package_path=zip_path,
        project_dir=proj_dir,
        mockup_path=proj_dir / "mockup.png",
        aod_mockup_path=aod_mockup_path,
        package_size_bytes=zip_path.stat().st_size,
    )
