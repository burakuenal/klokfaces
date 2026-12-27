"""
Garmin Connect IQ Monkey C WatchFace Project Exporter (`garmin-ciq`).

Generates a complete, sideload-ready Connect IQ WatchFace project (`manifest.xml`,
`monkey.jungle`, AngelCode `.fnt` custom bitmap fonts preserving exact Klokfaces
digit typography, active + low-power AOD `WatchFace` Monkey C source, and a local
self-signing `build_prg.sh` script for direct USB `/GARMIN/APPS/` sideloading with
zero Connect IQ Store account).
"""

from __future__ import annotations

import re
import shutil
import uuid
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


def _dominant_rgb_int(im: Image.Image) -> int:
    arr = np.asarray(im.convert("RGBA"))
    mask = arr[:, :, 3] > 64
    if not mask.any():
        return 0xFFFFFF
    rgb = np.median(arr[mask, :3], axis=0).astype(int)
    return (int(rgb[0]) << 16) | (int(rgb[1]) << 8) | int(rgb[2])


def _write_angelcode_bitmap_font(fonts_dir: Path, font_id: str, digits: list[Image.Image]) -> None:
    """Pack 0..9 RGBA glyphs into a horizontal PNG strip + AngelCode `.fnt` descriptor for Connect IQ."""
    gw, gh = digits[0].width, digits[0].height
    strip = Image.new("RGBA", (gw * 10, gh), (0, 0, 0, 0))
    chars_lines: list[str] = []
    for i in range(10):
        strip.alpha_composite(digits[i], (i * gw, 0))
        ascii_code = ord(str(i))
        chars_lines.append(
            f"char id={ascii_code:<3} x={i * gw:<4} y=0    width={gw:<3} height={gh:<3} "
            f"xoffset=0 yoffset=0 xadvance={gw:<3} page=0 chnl=15"
        )
    png_name = f"{font_id}.png"
    strip.save(fonts_dir / png_name)
    fnt_text = (
        f'info face="{font_id}" size={gh} bold=1 italic=0 charset="" unicode=0 stretchH=100 smooth=1 aa=1 padding=0,0,0,0 spacing=0,0\n'
        f"common lineHeight={gh} base={gh} scaleW={gw * 10} scaleH={gh} pages=1 packed=0\n"
        f'page id=0 file="{png_name}"\n'
        f"chars count=10\n"
        + "\n".join(chars_lines)
        + "\n"
    )
    (fonts_dir / f"{font_id}.fnt").write_text(fnt_text, encoding="utf-8")


def _pick_sample_frame_idx(layer: ImageListLayer) -> int:
    val = SAMPLE_VALUES.get(layer.source, 0)
    if layer.values_ranges:
        for ri, upper in enumerate(layer.values_ranges):
            if val <= upper:
                return min(ri, len(layer.frames) - 1)
        return len(layer.frames) - 1
    return val % len(layer.frames)


@register_exporter("garmin-ciq")
def export_garmin_ciq(
    active_ir: KlokFaceIR,
    aod_ir: Optional[KlokFaceIR],
    target: TargetDeviceProfile,
    out_dir: Path,
) -> ExportResult:
    if out_dir.exists():
        shutil.rmtree(out_dir)

    proj_dir = out_dir / f"garmin_{active_ir.slug}_{active_ir.lang}"
    src_dir = proj_dir / "source"
    draw_dir = proj_dir / "resources" / "drawables"
    fonts_dir = proj_dir / "resources" / "fonts"
    str_dir = proj_dir / "resources" / "strings"
    for d in (src_dir, draw_dir, fonts_dir, str_dir):
        d.mkdir(parents=True, exist_ok=True)

    w, h = target.width, target.height
    mockup = active_ir.mockup_image or render_ir_mockup(active_ir, target_shape_mask=target)
    mockup_path = out_dir / "mockup.png"
    mockup.save(mockup_path)
    mockup.resize((40, 40), Image.Resampling.LANCZOS).save(draw_dir / "launcher_icon.png")

    # Flatten static dial background (+ canonical small ImageListLayer frames) for low Connect IQ memory footprint
    dial_canvas = Image.new("RGBA", (w, h), active_ir.background_color)
    large_dynamic_lists: list[tuple[int, ImageListLayer]] = []
    for idx, layer in enumerate(active_ir.layers):
        if isinstance(layer, StaticLayer):
            dial_canvas.alpha_composite(layer.image, (layer.x, layer.y))
        elif isinstance(layer, RotationalMaskLayer):
            dial_canvas.alpha_composite(layer.background, (layer.x, layer.y))
        elif isinstance(layer, ImageListLayer) and layer.frames:
            if (
                layer.width >= w * 0.5
                and layer.height >= h * 0.5
                and layer.source in (DataSource.HOUR, DataSource.DAY, DataSource.WEEKDAY)
            ):
                large_dynamic_lists.append((idx, layer))
            else:
                dial_canvas.alpha_composite(layer.frames[_pick_sample_frame_idx(layer)], (layer.x, layer.y))
    dial_canvas.save(draw_dir / "dial_active.png")

    aod_mockup_path: Optional[Path] = None
    has_aod = aod_ir is not None and target.aod_supported
    if has_aod and aod_ir is not None:
        aod_canvas = Image.new("RGBA", (w, h), (0, 0, 0, 255))
        for layer in aod_ir.layers:
            if isinstance(layer, StaticLayer):
                aod_canvas.alpha_composite(layer.image, (layer.x, layer.y))
        aod_canvas.save(draw_dir / "dial_aod.png")
        aod_mockup = aod_ir.mockup_image or render_ir_mockup(aod_ir, target_shape_mask=target)
        aod_mockup_path = out_dir / "mockup_aod.png"
        aod_mockup.save(aod_mockup_path)

    # Collect custom bitmap fonts & draw commands
    font_entries: list[str] = []
    mc_loads: list[str] = ["_dialActive = WatchUi.loadResource(Rez.Drawables.DialActive);"]
    mc_vars: list[str] = ["private var _dialActive;", "private var _isSleep = false;"]
    if has_aod:
        mc_vars.append("private var _dialAod;")
        mc_loads.append("_dialAod = WatchUi.loadResource(Rez.Drawables.DialAod);")

    extra_drawable_xml: list[str] = []
    mc_list_draws: list[str] = []
    for l_idx, l_layer in large_dynamic_lists:
        n_fr = len(l_layer.frames)
        res_refs: list[str] = []
        for fi, fim in enumerate(l_layer.frames):
            fn = f"list_{l_idx}_f{fi}.png"
            fim.save(draw_dir / fn)
            rid = f"List{l_idx}F{fi}"
            extra_drawable_xml.append(f'  <bitmap id="{rid}" filename="{fn}" />')
            res_refs.append(f"Rez.Drawables.{rid}")
        mc_vars.append(f"private var _listIds{l_idx} = [{', '.join(res_refs)}];")
        mc_vars.append(f"private var _curListIdx{l_idx} = -1;")
        mc_vars.append(f"private var _curListBmp{l_idx} = null;")
        if l_layer.source == DataSource.HOUR:
            idx_mc = f"clockTime.hour % {n_fr}"
        elif l_layer.source == DataSource.WEEKDAY:
            idx_mc = f"(dateInfo.day_of_week - 1) % {n_fr}"
        else:
            if l_layer.values_ranges and l_layer.values_ranges == list(range(1, n_fr + 1)):
                idx_mc = f"(dateInfo.day - 1) < 0 ? 0 : (((dateInfo.day - 1) >= {n_fr}) ? {n_fr - 1} : (dateInfo.day - 1))"
            elif l_layer.values_ranges:
                parts = [f"(dateInfo.day <= {upper}) ? {ri}" for ri, upper in enumerate(l_layer.values_ranges)]
                idx_mc = " : ".join(parts) + f" : {n_fr - 1}"
            else:
                idx_mc = f"(dateInfo.day - 1) % {n_fr}"
        draw_stmt = f"if (_curListBmp{l_idx} != null) {{ dc.drawBitmap({l_layer.x}, {l_layer.y}, _curListBmp{l_idx}); }}"
        mc_list_draws.append(
            f"var _li{l_idx} = {idx_mc};\n"
            f"        if (_li{l_idx} != _curListIdx{l_idx}) {{\n"
            f"            _curListIdx{l_idx} = _li{l_idx};\n"
            f"            _curListBmp{l_idx} = WatchUi.loadResource(_listIds{l_idx}[_li{l_idx}]);\n"
            f"        }}\n"
            f"        {draw_stmt}"
        )

    mc_draws: list[str] = []
    for idx, layer in enumerate(active_ir.layers):
        if isinstance(layer, DigitalNumberLayer) and len(layer.digits) >= 10:
            fid = f"FontNum{idx}"
            _write_angelcode_bitmap_font(fonts_dir, fid.lower(), layer.digits)
            font_entries.append(f'  <font id="{fid}" filename="{fid.lower()}.fnt" antialias="true" />')
            mc_vars.append(f"private var _f{idx};")
            mc_loads.append(f"_f{idx} = WatchUi.loadResource(Rez.Fonts.{fid});")

            just = {
                TextAlign.LEFT: "Graphics.TEXT_JUSTIFY_LEFT",
                TextAlign.CENTER: "Graphics.TEXT_JUSTIFY_CENTER",
                TextAlign.RIGHT: "Graphics.TEXT_JUSTIFY_RIGHT",
            }[layer.align]
            val_expr = {
                DataSource.HOUR: 'clockTime.hour.format("%02d")',
                DataSource.MINUTE: 'clockTime.min.format("%02d")',
                DataSource.SECOND: 'clockTime.sec.format("%02d")',
                DataSource.DAY: 'dateInfo.day.format("%02d")',
                DataSource.MONTH: 'dateInfo.month.format("%02d")',
                DataSource.BATTERY: 'System.getSystemStats().battery.toNumber().toString()',
                DataSource.STEPS: ' stepsVal.toString()',
                DataSource.CALORIES: 'calsVal.toString()',
                DataSource.HEART_RATE: 'hrVal.toString()',
                DataSource.WEATHER_TEMP: '"21"',
            }.get(layer.source, 'clockTime.hour.format("%02d")')
            guard = "if (!_isSleep) { " if layer.source == DataSource.SECOND else ""
            guard_end = " }" if layer.source == DataSource.SECOND else ""
            mc_draws.append(f"{guard}dc.drawText({layer.x}, {layer.y}, _f{idx}, {val_expr}, {just});{guard_end}")

    # Vector polygon analog hands matching exact IR hand reach, width, and dominant color
    analog_hands = {l.source: l for l in active_ir.layers if isinstance(l, AnalogHandLayer)}
    for src_k, angle_expr, sleep_skip in (
        (DataSource.HOUR, "((clockTime.hour % 12) + clockTime.min / 60.0) * Math.PI / 6.0", False),
        (DataSource.MINUTE, "(clockTime.min + clockTime.sec / 60.0) * Math.PI / 30.0", False),
        (DataSource.SECOND, "clockTime.sec * Math.PI / 30.0", True),
    ):
        if src_k in analog_hands:
            hl = analog_hands[src_k]
            col_hex = f"0x{_dominant_rgb_int(hl.image):06X}"
            reach = max(14, hl.pivot_y - 2)
            tail = max(4, hl.image.height - hl.pivot_y - 2)
            hw = max(2, min(8, hl.image.width // 4))
            cond_open = "if (!_isSleep) {\n            " if sleep_skip else ""
            cond_close = "\n        }" if sleep_skip else ""
            mc_draws.append(
                f"{cond_open}drawRotatedHand(dc, {hl.center_x}, {hl.center_y}, {angle_expr}, {reach}, {tail}, {hw}, _isSleep ? 0x8E9298 : {col_hex});{cond_close}"
            )

    drawables_xml = (
        '<drawables>\n'
        '  <bitmap id="LauncherIcon" filename="launcher_icon.png" />\n'
        '  <bitmap id="DialActive" filename="dial_active.png" />\n'
        + ('  <bitmap id="DialAod" filename="dial_aod.png" />\n' if has_aod else "")
        + ("\n".join(extra_drawable_xml) + "\n" if extra_drawable_xml else "")
        + '</drawables>\n'
    )
    (draw_dir / "drawables.xml").write_text(drawables_xml, encoding="utf-8")

    if font_entries:
        (fonts_dir / "fonts.xml").write_text("<fonts>\n" + "\n".join(font_entries) + "\n</fonts>\n", encoding="utf-8")
    else:
        shutil.rmtree(fonts_dir)

    app_label = active_ir.title if active_ir.lang == "en" else f"{active_ir.title} TR"
    (str_dir / "strings.xml").write_text(
        f'<strings>\n  <string id="AppName">{app_label}</string>\n</strings>\n',
        encoding="utf-8",
    )

    app_uuid = uuid.uuid5(uuid.NAMESPACE_DNS, f"klokfaces.garmin.{active_ir.slug}.{active_ir.lang}.{target.id}").hex
    garmin_devs = target.exporter_params.get("garmin_devices", ["venu3", "fr965"])
    products_xml = "\n".join(f'      <iq:product id="{d}"/>' for d in garmin_devs)
    manifest_xml = (
        '<?xml version="1.0"?>\n'
        '<iq:manifest xmlns:iq="http://www.garmin.com/xml/connectiq" version="3">\n'
        f'  <iq:application entry="KlokFaceApp" id="{app_uuid}" launcherIcon="@Drawables.LauncherIcon" '
        f'minApiLevel="3.2.0" name="@Strings.AppName" type="watchface" version="1.0.0">\n'
        '    <iq:products>\n'
        f'{products_xml}\n'
        '    </iq:products>\n'
        '    <iq:permissions/>\n'
        '    <iq:languages><iq:language>eng</iq:language><iq:language>tur</iq:language></iq:languages>\n'
        '    <iq:barrels/>\n'
        '  </iq:application>\n'
        '</iq:manifest>\n'
    )
    (proj_dir / "manifest.xml").write_text(manifest_xml, encoding="utf-8")
    (proj_dir / "monkey.jungle").write_text("project.manifest = manifest.xml\n", encoding="utf-8")

    (src_dir / "KlokFaceApp.mc").write_text(
        "import Toybox.Application;\n"
        "import Toybox.Lang;\n"
        "import Toybox.WatchUi;\n\n"
        "class KlokFaceApp extends Application.AppBase {\n"
        "    function initialize() { AppBase.initialize(); }\n"
        "    function getInitialView() as [Views] or [Views, InputDelegates] {\n"
        "        return [ new KlokFaceView() ];\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )

    dial_draw_line = (
        "dc.drawBitmap(0, 0, (_isSleep && _dialAod != null) ? _dialAod : _dialActive);"
        if has_aod
        else "dc.drawBitmap(0, 0, _dialActive);"
    )
    view_mc = (
        "import Toybox.Activity;\n"
        "import Toybox.ActivityMonitor;\n"
        "import Toybox.Graphics;\n"
        "import Toybox.Lang;\n"
        "import Toybox.Math;\n"
        "import Toybox.System;\n"
        "import Toybox.Time;\n"
        "import Toybox.Time.Gregorian;\n"
        "import Toybox.WatchUi;\n\n"
        "class KlokFaceView extends WatchUi.WatchFace {\n"
        + "\n".join(f"    {v}" for v in mc_vars)
        + "\n\n    function initialize() {\n"
        "        WatchFace.initialize();\n"
        "    }\n\n"
        "    function onLayout(dc as Dc) as Void {\n"
        + "\n".join(f"        {ld}" for ld in mc_loads)
        + "\n    }\n\n"
        "    private function drawRotatedHand(dc as Dc, cx as Number, cy as Number, ang as Float, reach as Number, tail as Number, hw as Number, col as Number) as Void {\n"
        "        var s = Math.sin(ang);\n"
        "        var c = Math.cos(ang);\n"
        "        var pts = [\n"
        "            [cx + (-hw * c - tail * s), cy + (-hw * s + tail * c)],\n"
        "            [cx + (-hw * c + reach * s), cy + (-hw * s - reach * c)],\n"
        "            [cx + (hw * c + reach * s), cy + (hw * s - reach * c)],\n"
        "            [cx + (hw * c - tail * s), cy + (hw * s + tail * c)]\n"
        "        ];\n"
        "        dc.setColor(col, Graphics.COLOR_TRANSPARENT);\n"
        "        dc.fillPolygon(pts);\n"
        "    }\n\n"
        "    function onUpdate(dc as Dc) as Void {\n"
        "        dc.setColor(Graphics.COLOR_BLACK, Graphics.COLOR_BLACK);\n"
        "        dc.clear();\n"
        f"        {dial_draw_line}\n"
        "        var clockTime = System.getClockTime();\n"
        "        var dateInfo = Gregorian.info(Time.now(), Time.FORMAT_SHORT);\n"
        "        var actInfo = ActivityMonitor.getInfo();\n"
        "        var stepsVal = (actInfo != null && actInfo.steps != null) ? actInfo.steps : 0;\n"
        "        var calsVal = (actInfo != null && actInfo.calories != null) ? actInfo.calories : 0;\n"
        "        var curAct = Activity.getActivityInfo();\n"
        "        var hrVal = (curAct != null && curAct.currentHeartRate != null) ? curAct.currentHeartRate : 72;\n"
        + ("\n".join(f"        {ld}" for ld in mc_list_draws) + "\n" if mc_list_draws else "")
        + "\n".join(f"        {dr}" for dr in mc_draws)
        + "\n    }\n\n"
        "    function onEnterSleep() as Void { _isSleep = true; WatchUi.requestUpdate(); }\n"
        "    function onExitSleep() as Void { _isSleep = false; WatchUi.requestUpdate(); }\n"
        "}\n"
    )
    (src_dir / "KlokFaceView.mc").write_text(view_mc, encoding="utf-8")

    default_dev = garmin_devs[0]
    prg_name = re.sub(r"[^a-z0-9_]", "_", f"klok_{active_ir.slug}_{active_ir.lang}".lower()) + ".prg"
    build_prg_sh = (
        "#!/usr/bin/env bash\n"
        "# Compile Connect IQ .prg locally with an auto-generated RSA key & sideload to /GARMIN/APPS/ (zero store account!)\n"
        "set -euo pipefail\n"
        f'DEVICE="${{1:-{default_dev}}}"\n'
        'KEY="build/developer_key.der"\n'
        'mkdir -p build\n'
        'if [ ! -f "$KEY" ]; then\n'
        '  openssl genrsa -out build/developer_key.pem 4096\n'
        '  openssl pkcs8 -topk8 -inform PEM -outform DER -in build/developer_key.pem -out "$KEY" -nocrypt\n'
        'fi\n'
        f'monkeyc -o "build/{prg_name}" -f monkey.jungle -y "$KEY" -d "$DEVICE" -w\n'
        f'echo "Compiled sideload binary -> build/{prg_name}"\n'
        f'echo "Copy build/{prg_name} into /GARMIN/APPS/ on your USB-connected Garmin watch."\n'
    )
    bsh = proj_dir / "build_prg.sh"
    bsh.write_text(build_prg_sh, encoding="utf-8")
    bsh.chmod(0o755)

    zip_path = out_dir / f"{active_ir.slug}_{active_ir.lang}_{target.id}.garmin.zip"
    zip_directory(proj_dir, zip_path)

    return ExportResult(
        face_slug=active_ir.slug,
        face_title=active_ir.title,
        lang=active_ir.lang,
        target_id=target.id,
        target_model=target.model,
        exporter="garmin-ciq",
        delivery_tier=target.delivery_tier,
        package_path=zip_path,
        project_dir=proj_dir,
        mockup_path=mockup_path,
        aod_mockup_path=aod_mockup_path,
        package_size_bytes=zip_path.stat().st_size,
    )
