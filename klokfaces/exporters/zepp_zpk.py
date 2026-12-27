"""
Pure-Python Amazfit / Zepp OS (`.zpk` & `device.zip`) Direct Watchface Compiler.

Builds 100% ready-to-sideload `.zpk` packages natively in Python (zero external `.exe`
or Zepp account required!) supporting 30+ Amazfit smartwatches via Zepp App hidden
Developer Mode QR scanner (`klokfaces serve-zepp`) or Gadgetbridge.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path
from typing import Optional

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

_ZEPP_DATA_TYPE = {
    DataSource.BATTERY: "hmUI.data_type.BATTERY",
    DataSource.STEPS: "hmUI.data_type.STEP",
    DataSource.HEART_RATE: "hmUI.data_type.HEART",
    DataSource.CALORIES: "hmUI.data_type.CAL",
    DataSource.WEATHER_TEMP: "hmUI.data_type.WEATHER_CURRENT",
}

_ZEPP_ALIGN = {
    TextAlign.LEFT: "hmUI.align.LEFT",
    TextAlign.CENTER: "hmUI.align.CENTER_H",
    TextAlign.RIGHT: "hmUI.align.RIGHT",
}


def _deterministic_zepp_app_id(slug: str, lang: str, target_id: str) -> int:
    digest = hashlib.sha1(f"klokfaces:{slug}:{lang}:{target_id}".encode("utf-8")).hexdigest()
    return 1020000 + (int(digest[:6], 16) % 850000)


def _emit_scene_widgets(
    ir: KlokFaceIR,
    assets_dir: Path,
    prefix: str,
    show_level_expr: str,
    dynamic_lists: Optional[list[dict]] = None,
) -> list[str]:
    """Save IR sprites into `assets_dir` and return JS statements creating `hmUI` widgets."""
    js_lines: list[str] = []
    analog_hands: dict[DataSource, AnalogHandLayer] = {}
    digital_time: dict[DataSource, DigitalNumberLayer] = {}
    digital_date: dict[DataSource, DigitalNumberLayer] = {}

    for idx, layer in enumerate(ir.layers):
        tag = f"{prefix}_{idx}"
        if isinstance(layer, StaticLayer):
            fn = f"{tag}.png"
            layer.image.save(assets_dir / fn)
            js_lines.append(
                f"hmUI.createWidget(hmUI.widget.IMG, {{ x: {layer.x}, y: {layer.y}, "
                f"w: {layer.width}, h: {layer.height}, src: '{fn}', show_level: {show_level_expr} }});"
            )
        elif isinstance(layer, RotationalMaskLayer):
            # Render static base + active ring backdrop
            fn_bg = f"{tag}_bg.png"
            layer.background.save(assets_dir / fn_bg)
            js_lines.append(
                f"hmUI.createWidget(hmUI.widget.IMG, {{ x: {layer.x}, y: {layer.y}, "
                f"src: '{fn_bg}', show_level: {show_level_expr} }});"
            )
        elif isinstance(layer, AnalogHandLayer):
            analog_hands[layer.source] = layer
        elif isinstance(layer, DigitalNumberLayer):
            if layer.source in (DataSource.HOUR, DataSource.MINUTE, DataSource.SECOND) and layer.source not in digital_time:
                digital_time[layer.source] = layer
            elif layer.source in (DataSource.DAY, DataSource.MONTH) and layer.source not in digital_date:
                digital_date[layer.source] = layer
            elif layer.source in _ZEPP_DATA_TYPE and len(layer.digits) >= 10:
                arr_names: list[str] = []
                for di in range(10):
                    dfn = f"{tag}_d{di}.png"
                    layer.digits[di].save(assets_dir / dfn)
                    arr_names.append(f"'{dfn}'")
                unit_prop = ""
                if layer.suffix_image is not None:
                    ufn = f"{tag}_unit.png"
                    layer.suffix_image.save(assets_dir / ufn)
                    unit_prop = f"unit_sc: '{ufn}', unit_tc: '{ufn}', unit_en: '{ufn}', "
                box_w = layer.glyph_width * layer.max_digits + (layer.suffix_image.width if layer.suffix_image else 0) + 12
                if layer.align == TextAlign.CENTER:
                    bx = layer.x - box_w // 2
                elif layer.align == TextAlign.RIGHT:
                    bx = layer.x - box_w
                else:
                    bx = layer.x
                js_lines.append(
                    f"hmUI.createWidget(hmUI.widget.TEXT_IMG, {{ "
                    f"x: {bx}, y: {layer.y}, w: {box_w}, h: {layer.glyph_height}, "
                    f"font_array: [{', '.join(arr_names)}], "
                    f"{unit_prop}"
                    f"h_space: {layer.spacing}, align_h: {_ZEPP_ALIGN[layer.align]}, "
                    f"padding: {'true' if layer.zero_pad else 'false'}, "
                    f"type: {_ZEPP_DATA_TYPE[layer.source]}, show_level: {show_level_expr} }});"
                )
        elif isinstance(layer, ImageListLayer) and layer.frames:
            if layer.source == DataSource.WEEKDAY and len(layer.frames) >= 7:
                # IR is [0=Sun, 1=Mon..6=Sat]; Zepp OS IMG_WEEK requires [Mon..Sat, Sun]!
                zepp_order = [layer.frames[1], layer.frames[2], layer.frames[3], layer.frames[4], layer.frames[5], layer.frames[6], layer.frames[0]]
                wnames: list[str] = []
                for wi, wim in enumerate(zepp_order):
                    wfn = f"{tag}_w{wi}.png"
                    wim.save(assets_dir / wfn)
                    wnames.append(f"'{wfn}'")
                arr_js = f"[{', '.join(wnames)}]"
                js_lines.append(
                    f"hmUI.createWidget(hmUI.widget.IMG_WEEK, {{ "
                    f"x: {layer.x}, y: {layer.y}, week_en: {arr_js}, week_sc: {arr_js}, week_tc: {arr_js}, "
                    f"show_level: {show_level_expr} }});"
                )
            elif layer.source == DataSource.SECOND and len(layer.frames) >= 2:
                for fi, fim in enumerate(layer.frames):
                    fim.save(assets_dir / f"{tag}_f{fi}.png")
                js_lines.append(
                    f"hmUI.createWidget(hmUI.widget.IMG_ANIM, {{ "
                    f"x: {layer.x}, y: {layer.y}, anim_path: '', anim_prefix: '{tag}_f', "
                    f"anim_ext: 'png', anim_fps: 12, anim_size: {len(layer.frames)}, "
                    f"repeat_count: 0, anim_status: hmUI.anim_status.START, "
                    f"show_level: {show_level_expr} }});"
                )
            elif layer.source in (DataSource.HOUR, DataSource.DAY):
                fnames = []
                for fi, fim in enumerate(layer.frames):
                    ffn = f"{tag}_f{fi}.png"
                    fim.save(assets_dir / ffn)
                    fnames.append(ffn)
                var_name = f"w_{tag}"
                js_lines.append(
                    f"const {var_name} = hmUI.createWidget(hmUI.widget.IMG, {{ "
                    f"x: {layer.x}, y: {layer.y}, src: '{fnames[0]}', show_level: {show_level_expr} }});"
                )
                if dynamic_lists is not None:
                    dynamic_lists.append(
                        {
                            "var": var_name,
                            "source": layer.source.value,
                            "frames": fnames,
                            "values_ranges": list(layer.values_ranges),
                        }
                    )
            else:
                fnames: list[str] = []
                for fi, fim in enumerate(layer.frames):
                    ffn = f"{tag}_f{fi}.png"
                    fim.save(assets_dir / ffn)
                    fnames.append(f"'{ffn}'")
                dtype = {
                    DataSource.BATTERY_PCT: "hmUI.data_type.BATTERY",
                    DataSource.STEPS_PCT: "hmUI.data_type.STEP",
                    DataSource.CALORIES_PCT: "hmUI.data_type.CAL",
                    DataSource.WEATHER_TYPE: "hmUI.data_type.WEATHER",
                }.get(layer.source)
                if dtype:
                    js_lines.append(
                        f"hmUI.createWidget(hmUI.widget.IMG_LEVEL, {{ "
                        f"x: {layer.x}, y: {layer.y}, image_array: [{', '.join(fnames)}], "
                        f"image_length: {len(fnames)}, type: {dtype}, show_level: {show_level_expr} }});"
                    )
                else:
                    js_lines.append(
                        f"hmUI.createWidget(hmUI.widget.IMG, {{ x: {layer.x}, y: {layer.y}, "
                        f"src: {fnames[0]}, show_level: {show_level_expr} }});"
                    )

    # Emit grouped IMG_DATE if present
    if digital_date:
        props = [f"show_level: {show_level_expr}"]
        for key, field_prefix in ((DataSource.MONTH, "month"), (DataSource.DAY, "day")):
            if key in digital_date and len(digital_date[key].digits) >= 10:
                dl = digital_date[key]
                dnames = []
                for di in range(10):
                    dfn = f"{prefix}_{field_prefix}_d{di}.png"
                    dl.digits[di].save(assets_dir / dfn)
                    dnames.append(f"'{dfn}'")
                arr_js = f"[{', '.join(dnames)}]"
                sx = dl.x - (dl.glyph_width * 2) // 2 if dl.align == TextAlign.CENTER else dl.x
                props.extend([
                    f"{field_prefix}_startX: {sx}",
                    f"{field_prefix}_startY: {dl.y}",
                    f"{field_prefix}_en_array: {arr_js}",
                    f"{field_prefix}_sc_array: {arr_js}",
                    f"{field_prefix}_tc_array: {arr_js}",
                    f"{field_prefix}_zero: {1 if dl.zero_pad else 0}",
                    f"{field_prefix}_space: {dl.spacing}",
                ])
        js_lines.append(f"hmUI.createWidget(hmUI.widget.IMG_DATE, {{ {', '.join(props)} }});")

    # Emit grouped IMG_TIME if present
    if digital_time:
        props = [f"show_level: {show_level_expr}"]
        for key, field_prefix in (
            (DataSource.HOUR, "hour"),
            (DataSource.MINUTE, "minute"),
            (DataSource.SECOND, "second"),
        ):
            if key in digital_time and len(digital_time[key].digits) >= 10:
                tl = digital_time[key]
                dnames = []
                for di in range(10):
                    dfn = f"{prefix}_{field_prefix}_d{di}.png"
                    tl.digits[di].save(assets_dir / dfn)
                    dnames.append(f"'{dfn}'")
                arr_js = f"[{', '.join(dnames)}]"
                sx = tl.x - (tl.glyph_width * 2) // 2 if tl.align == TextAlign.CENTER else tl.x
                props.extend([
                    f"{field_prefix}_startX: {sx}",
                    f"{field_prefix}_startY: {tl.y}",
                    f"{field_prefix}_array: {arr_js}",
                    f"{field_prefix}_zero: {1 if tl.zero_pad else 0}",
                    f"{field_prefix}_space: {tl.spacing}",
                ])
        js_lines.append(f"hmUI.createWidget(hmUI.widget.IMG_TIME, {{ {', '.join(props)} }});")

    # Emit TIME_POINTER on top so hands overlay complications authentically
    if analog_hands:
        ptr_props = [f"show_level: {show_level_expr}"]
        for key, prefix_k in (
            (DataSource.HOUR, "hour"),
            (DataSource.MINUTE, "minute"),
            (DataSource.SECOND, "second"),
        ):
            if key in analog_hands:
                hl = analog_hands[key]
                hfn = f"{prefix}_hand_{prefix_k}.png"
                hl.image.save(assets_dir / hfn)
                ptr_props.extend([
                    f"{prefix_k}_centerX: {hl.center_x}",
                    f"{prefix_k}_centerY: {hl.center_y}",
                    f"{prefix_k}_posX: {hl.pivot_x}",
                    f"{prefix_k}_posY: {hl.pivot_y}",
                    f"{prefix_k}_path: '{hfn}'",
                ])
        js_lines.append(f"hmUI.createWidget(hmUI.widget.TIME_POINTER, {{ {', '.join(ptr_props)} }});")

    return js_lines


@register_exporter("zepp-zpk")
def export_zepp_zpk(
    active_ir: KlokFaceIR,
    aod_ir: Optional[KlokFaceIR],
    target: TargetDeviceProfile,
    out_dir: Path,
) -> ExportResult:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    dev_root = out_dir / "device_src"
    assets_dir = dev_root / "assets" / str(target.width)
    wf_js_dir = dev_root / "watchface"
    assets_dir.mkdir(parents=True, exist_ok=True)
    wf_js_dir.mkdir(parents=True, exist_ok=True)

    mockup = active_ir.mockup_image or render_ir_mockup(active_ir, target_shape_mask=target)
    mockup_path = out_dir / "mockup.png"
    mockup.save(mockup_path)
    icon_img = mockup.resize(target.preview_size, Image.Resampling.LANCZOS)
    icon_img.save(assets_dir / "icon.png")

    js_body: list[str] = []
    dynamic_lists: list[dict] = []
    js_body.extend(_emit_scene_widgets(active_ir, assets_dir, "act", "hmUI.show_level.ONLY_NORMAL", dynamic_lists))

    aod_mockup_path: Optional[Path] = None
    if aod_ir is not None and target.aod_supported:
        js_body.extend(_emit_scene_widgets(aod_ir, assets_dir, "aod", "hmUI.show_level.ONAL_AOD", dynamic_lists))
        aod_mockup = aod_ir.mockup_image or render_ir_mockup(aod_ir, target_shape_mask=target)
        aod_mockup_path = out_dir / "mockup_aod.png"
        aod_mockup.save(aod_mockup_path)

    if dynamic_lists:
        js_body.append("const _timeSensor = hmSensor.createSensor(hmSensor.id.TIME);")
        js_body.append("const _resolveIdx = (val, vr, len) => {")
        js_body.append("  if (vr && vr.length > 0) { for (let i = 0; i < vr.length; i++) { if (val <= vr[i]) return Math.min(i, len - 1); } return len - 1; }")
        js_body.append("  return ((val % len) + len) % len;")
        js_body.append("};")
        js_body.append("const _syncDynamic = () => {")
        js_body.append("  const _h = _timeSensor.hour || 0;")
        js_body.append("  const _d = _timeSensor.day || 1;")
        for dl in dynamic_lists:
            frames_js = ", ".join(f"'{f}'" for f in dl["frames"])
            vr_js = ", ".join(str(v) for v in dl["values_ranges"])
            val_sym = "_h" if dl["source"] == "hour" else "_d"
            js_body.append(
                f"  {dl['var']}.setProperty(hmUI.prop.SRC, [{frames_js}][_resolveIdx({val_sym}, [{vr_js}], {len(dl['frames'])})]);"
            )
        js_body.append("};")
        js_body.append("_syncDynamic();")
        js_body.append("if (typeof _timeSensor.addEventListener === 'function') { _timeSensor.addEventListener(_timeSensor.event.MINUTEEND, _syncDynamic); }")

    index_js = (
        "// Auto-generated by Klokfaces Zepp OS Exporter (Store-Free Direct Sideload)\n"
        "WatchFace({\n"
        "  build() {\n"
        + "\n".join(f"    {line}" for line in js_body)
        + "\n  },\n"
        "  onInit() {},\n"
        "  onDestroy() {}\n"
        "});\n"
    )
    (wf_js_dir / "index.js").write_text(index_js, encoding="utf-8")
    (dev_root / "app.js").write_text("App({ globalData: {}, onCreate() {}, onDestroy() {} });\n", encoding="utf-8")

    app_id = _deterministic_zepp_app_id(active_ir.slug, active_ir.lang, target.id)
    dev_source = int(target.exporter_params.get("device_source", 7930112))
    dev_name = str(target.exporter_params.get("device_name", target.model))

    app_json = {
        "configVersion": "v3",
        "app": {
            "appId": app_id,
            "appName": f"{active_ir.title}" if active_ir.lang == "en" else f"{active_ir.title} TR",
            "appType": "watchface",
            "version": {"code": 1, "name": "1.0.0"},
            "icon": "icon.png",
            "vender": "Klokfaces",
            "description": f"Klokfaces {active_ir.title} ({active_ir.lang.upper()}) — store-free Zepp OS watchface",
        },
        "permissions": [],
        "runtime": {
            "apiVersion": {"compatible": "2.0.0", "target": "3.0.0", "minVersion": "2.0.0"},
        },
        "targets": {
            dev_name: {
                "module": {
                    "watchface": {
                        "path": "watchface/index",
                        "main": 1,
                        "editable": 0,
                        "lockscreen": 1 if (aod_ir is not None and target.aod_supported) else 0,
                        "hightCost": 0,
                    }
                },
                "platforms": [{"st": "r" if target.is_round else "s", "dw": target.width, "deviceSource": dev_source}],
                "designWidth": target.width,
            }
        },
        "i18n": {"en-US": {"appName": active_ir.title}},
        "defaultLanguage": "en-US",
    }
    (dev_root / "app.json").write_text(json.dumps(app_json, indent=2), encoding="utf-8")

    # 1. Pack `device.zip` (assets flattened under assets/ + watchface/index.js + app.json + app.js)
    device_zip_path = out_dir / "device.zip"
    with zipfile.ZipFile(device_zip_path, "w", compression=zipfile.ZIP_DEFLATED) as dzf:
        dzf.write(dev_root / "app.json", "app.json")
        dzf.write(dev_root / "app.js", "app.js")
        dzf.write(wf_js_dir / "index.js", "watchface/index.js")
        for asset_file in sorted(assets_dir.glob("*.png")):
            dzf.write(asset_file, f"assets/{asset_file.name}")

    # 2. Wrap into outer `.zpk` installable package (`device.zip` + `manifest.json`)
    zpk_name = f"{active_ir.slug}_{active_ir.lang}_{target.id}.zpk"
    zpk_path = out_dir / zpk_name
    zpk_manifest = {
        "appId": app_id,
        "appName": active_ir.title,
        "version": "1.0.0",
        "deviceSource": [dev_source],
        "designWidth": target.width,
        "shape": target.shape,
    }
    with zipfile.ZipFile(zpk_path, "w", compression=zipfile.ZIP_DEFLATED) as zpk:
        zpk.write(device_zip_path, "device.zip")
        zpk.writestr("manifest.json", json.dumps(zpk_manifest, indent=2))

    return ExportResult(
        face_slug=active_ir.slug,
        face_title=active_ir.title,
        lang=active_ir.lang,
        target_id=target.id,
        target_model=target.model,
        exporter="zepp-zpk",
        delivery_tier=target.delivery_tier,
        package_path=zpk_path,
        project_dir=out_dir,
        mockup_path=mockup_path,
        aod_mockup_path=aod_mockup_path,
        package_size_bytes=zpk_path.stat().st_size,
    )
