"""
Wear OS 4 / 5 / 6 Declarative Watch Face Format (`wff-xml`) Bundle Exporter.

Generates a 100% codeless (`android:hasCode="false"`) Android WFF Watchface module
with custom `<BitmapFonts>`, `<AnalogClock>`, telemetry `<Template>` bindings, and
burn-in-safe `<Variant mode="AMBIENT">` AOD switching, plus a local self-signed APK
build script (`build_apk.sh`) for local ADB / Bugjaeger Wireless Debugging sideloading.
"""

from __future__ import annotations

import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Optional
from xml.dom import minidom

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

_WFF_TEMPLATE_EXPR: dict[DataSource, str] = {
    DataSource.HOUR: "[HOUR_0_23_Z]",
    DataSource.MINUTE: "[MINUTE_Z]",
    DataSource.SECOND: "[SECOND_Z]",
    DataSource.DAY: "[DAY_Z]",
    DataSource.MONTH: "[MONTH_Z]",
    DataSource.BATTERY: "[BATT_PER]",
    DataSource.STEPS: "[STEP_COUNT]",
    DataSource.HEART_RATE: "[HEART_RATE]",
    DataSource.CALORIES: "[CALORIE]",
    DataSource.WEATHER_TEMP: "21",
}

_WFF_ALIGN: dict[TextAlign, str] = {
    TextAlign.LEFT: "START",
    TextAlign.CENTER: "CENTER",
    TextAlign.RIGHT: "END",
}


def _sanitize_res_name(name: str) -> str:
    cleaned = re.sub(r"[^a-z0-9_]", "_", name.lower())
    return f"r_{cleaned}" if not cleaned or not cleaned[0].isalpha() else cleaned


def _populate_wff_group(
    group_el: ET.Element,
    bitmap_fonts_el: ET.Element,
    ir: KlokFaceIR,
    drawable_dir: Path,
    prefix: str,
    w: int,
    h: int,
) -> None:
    analog_hands: dict[DataSource, AnalogHandLayer] = {}

    for idx, layer in enumerate(ir.layers):
        rbase = _sanitize_res_name(f"{prefix}_{idx}_{layer.name}")
        if isinstance(layer, StaticLayer):
            layer.image.save(drawable_dir / f"{rbase}.png")
            pi = ET.SubElement(
                group_el,
                "PartImage",
                {"x": str(layer.x), "y": str(layer.y), "width": str(layer.width), "height": str(layer.height)},
            )
            ET.SubElement(pi, "Image", {"resource": rbase})
        elif isinstance(layer, RotationalMaskLayer):
            layer.background.save(drawable_dir / f"{rbase}_bg.png")
            pi = ET.SubElement(
                group_el,
                "PartImage",
                {
                    "x": str(layer.x),
                    "y": str(layer.y),
                    "width": str(layer.background.width),
                    "height": str(layer.background.height),
                },
            )
            ET.SubElement(pi, "Image", {"resource": f"{rbase}_bg"})
        elif isinstance(layer, AnalogHandLayer):
            analog_hands[layer.source] = layer
        elif isinstance(layer, DigitalNumberLayer) and len(layer.digits) >= 10:
            font_name = f"bf_{rbase}"
            bf = ET.SubElement(bitmap_fonts_el, "BitmapFont", {"name": font_name})
            for di in range(10):
                dres = f"{rbase}_d{di}"
                layer.digits[di].save(drawable_dir / f"{dres}.png")
                ET.SubElement(
                    bf,
                    "Character",
                    {
                        "name": str(di),
                        "resource": dres,
                        "width": str(layer.glyph_width),
                        "height": str(layer.glyph_height),
                    },
                )
            unit_char = ""
            if layer.suffix_image is not None:
                ures = f"{rbase}_u"
                layer.suffix_image.save(drawable_dir / f"{ures}.png")
                ET.SubElement(
                    bf,
                    "Character",
                    {
                        "name": "%",
                        "resource": ures,
                        "width": str(layer.suffix_image.width),
                        "height": str(layer.suffix_image.height),
                    },
                )
                unit_char = "%"

            box_w = layer.glyph_width * layer.max_digits + (layer.suffix_image.width if layer.suffix_image else 0) + 8
            if layer.align == TextAlign.CENTER:
                bx = max(0, layer.x - box_w // 2)
            elif layer.align == TextAlign.RIGHT:
                bx = max(0, layer.x - box_w)
            else:
                bx = max(0, layer.x)

            pt = ET.SubElement(
                group_el,
                "PartText",
                {"x": str(bx), "y": str(layer.y), "width": str(box_w), "height": str(layer.glyph_height + 2)},
            )
            txt = ET.SubElement(pt, "Text", {"align": _WFF_ALIGN[layer.align]})
            bf_ref = ET.SubElement(txt, "BitmapFont", {"family": font_name, "size": str(layer.glyph_height)})
            tmpl = ET.SubElement(bf_ref, "Template")
            expr = _WFF_TEMPLATE_EXPR.get(layer.source, "[HOUR_0_23_Z]")
            tmpl.text = f"%s{unit_char}"
            ET.SubElement(tmpl, "Parameter", {"expression": expr})
        elif isinstance(layer, ImageListLayer) and layer.frames:
            n_frames = len(layer.frames)
            if layer.source == DataSource.WEEKDAY and n_frames >= 7:
                # WFF [DAY_OF_WEEK]: 1=Sunday, 2=Monday, ..., 7=Saturday (matches IR 0..6 + 1!)
                cond = ET.SubElement(group_el, "Condition")
                exprs = ET.SubElement(cond, "Expressions")
                for wi in range(7):
                    wres = f"{rbase}_w{wi}"
                    layer.frames[wi].save(drawable_dir / f"{wres}.png")
                    exp_name = f"dow_{rbase}_{wi}"
                    if wi < 6:
                        exp_el = ET.SubElement(exprs, "Expression", {"name": exp_name})
                        exp_el.text = f"[DAY_OF_WEEK] == {wi + 1}"
                    cmp_el = ET.SubElement(
                        cond,
                        "Compare" if wi < 6 else "Default",
                        {"expression": exp_name} if wi < 6 else {},
                    )
                    pi = ET.SubElement(
                        cmp_el,
                        "PartImage",
                        {"x": str(layer.x), "y": str(layer.y), "width": str(layer.width), "height": str(layer.height)},
                    )
                    ET.SubElement(pi, "Image", {"resource": wres})
            elif layer.source == DataSource.HOUR:
                cond = ET.SubElement(group_el, "Condition")
                exprs = ET.SubElement(cond, "Expressions")
                for hi, hfr in enumerate(layer.frames):
                    hres = f"{rbase}_h{hi}"
                    hfr.save(drawable_dir / f"{hres}.png")
                    exp_name = f"hr_{rbase}_{hi}"
                    if hi < n_frames - 1:
                        exp_el = ET.SubElement(exprs, "Expression", {"name": exp_name})
                        if n_frames == 12:
                            exp_el.text = f"[HOUR_0_11] == {hi}"
                        elif n_frames == 24:
                            exp_el.text = f"[HOUR_0_23] == {hi}"
                        else:
                            exp_el.text = f"([HOUR_0_23] % {n_frames}) == {hi}"
                    cmp_el = ET.SubElement(
                        cond,
                        "Compare" if hi < n_frames - 1 else "Default",
                        {"expression": exp_name} if hi < n_frames - 1 else {},
                    )
                    pi = ET.SubElement(
                        cmp_el,
                        "PartImage",
                        {"x": str(layer.x), "y": str(layer.y), "width": str(layer.width), "height": str(layer.height)},
                    )
                    ET.SubElement(pi, "Image", {"resource": hres})
            elif layer.source == DataSource.DAY:
                cond = ET.SubElement(group_el, "Condition")
                exprs = ET.SubElement(cond, "Expressions")
                for di, dfr in enumerate(layer.frames):
                    dres = f"{rbase}_d{di}"
                    dfr.save(drawable_dir / f"{dres}.png")
                    exp_name = f"day_{rbase}_{di}"
                    if di < n_frames - 1:
                        exp_el = ET.SubElement(exprs, "Expression", {"name": exp_name})
                        if di < len(layer.values_ranges):
                            exp_el.text = f"[DAY] <= {layer.values_ranges[di]}"
                        else:
                            exp_el.text = f"(([DAY] - 1) % {n_frames}) == {di}"
                    cmp_el = ET.SubElement(
                        cond,
                        "Compare" if di < n_frames - 1 else "Default",
                        {"expression": exp_name} if di < n_frames - 1 else {},
                    )
                    pi = ET.SubElement(
                        cmp_el,
                        "PartImage",
                        {"x": str(layer.x), "y": str(layer.y), "width": str(layer.width), "height": str(layer.height)},
                    )
                    ET.SubElement(pi, "Image", {"resource": dres})
            elif layer.source == DataSource.SECOND:
                cond = ET.SubElement(group_el, "Condition")
                exprs = ET.SubElement(cond, "Expressions")
                for si, sfr in enumerate(layer.frames):
                    sres = f"{rbase}_s{si}"
                    sfr.save(drawable_dir / f"{sres}.png")
                    exp_name = f"sec_{rbase}_{si}"
                    if si < n_frames - 1:
                        exp_el = ET.SubElement(exprs, "Expression", {"name": exp_name})
                        exp_el.text = f"(floor([SECOND_MILLISECOND] * 6) % {n_frames}) == {si}"
                    cmp_el = ET.SubElement(
                        cond,
                        "Compare" if si < n_frames - 1 else "Default",
                        {"expression": exp_name} if si < n_frames - 1 else {},
                    )
                    pi = ET.SubElement(
                        cmp_el,
                        "PartImage",
                        {"x": str(layer.x), "y": str(layer.y), "width": str(layer.width), "height": str(layer.height)},
                    )
                    ET.SubElement(pi, "Image", {"resource": sres})
            else:
                # Default representative frame (or battery/steps ranged condition)
                mid_idx = min(n_frames - 1, max(0, n_frames // 2))
                fres = f"{rbase}_f0"
                layer.frames[mid_idx].save(drawable_dir / f"{fres}.png")
                pi = ET.SubElement(
                    group_el,
                    "PartImage",
                    {"x": str(layer.x), "y": str(layer.y), "width": str(layer.width), "height": str(layer.height)},
                )
                ET.SubElement(pi, "Image", {"resource": fres})

    if analog_hands:
        ac = ET.SubElement(
            group_el,
            "AnalogClock",
            {"x": "0", "y": "0", "width": str(w), "height": str(h)},
        )
        tag_map = (
            (DataSource.HOUR, "HourHand", {" sweep": False}),
            (DataSource.MINUTE, "MinuteHand", {}),
            (DataSource.SECOND, "SecondHand", {}),
        )
        for src_k, xml_tag, _ in tag_map:
            if src_k not in analog_hands:
                continue
            hl = analog_hands[src_k]
            hres = _sanitize_res_name(f"{prefix}_{xml_tag.lower()}")
            hl.image.save(drawable_dir / f"{hres}.png")
            piv_x_norm = round(hl.pivot_x / max(1, hl.image.width), 4)
            piv_y_norm = round(hl.pivot_y / max(1, hl.image.height), 4)
            hx = hl.center_x - hl.pivot_x
            hy = hl.center_y - hl.pivot_y
            h_el = ET.SubElement(
                ac,
                xml_tag,
                {
                    "resource": hres,
                    "x": str(hx),
                    "y": str(hy),
                    "width": str(hl.image.width),
                    "height": str(hl.image.height),
                    "pivotX": f"{piv_x_norm:.4f}",
                    "pivotY": f"{piv_y_norm:.4f}",
                },
            )
            if src_k == DataSource.SECOND:
                ET.SubElement(h_el, "Sweep", {"frequency": "15"})


@register_exporter("wear-os-wff")
def export_wear_os_wff(
    active_ir: KlokFaceIR,
    aod_ir: Optional[KlokFaceIR],
    target: TargetDeviceProfile,
    out_dir: Path,
) -> ExportResult:
    if out_dir.exists():
        shutil.rmtree(out_dir)

    pkg_slug = re.sub(r"[^a-z0-9]", "", f"{active_ir.slug}{active_ir.lang}".lower())
    java_pkg = f"com.klokfaces.wf.{pkg_slug}"

    proj_dir = out_dir / f"wff_{active_ir.slug}_{active_ir.lang}"
    res_dir = proj_dir / "app" / "src" / "main" / "res"
    drawable_dir = res_dir / "drawable-nodpi"
    raw_dir = res_dir / "raw"
    xml_dir = res_dir / "xml"
    values_dir = res_dir / "values"
    for d in (drawable_dir, raw_dir, xml_dir, values_dir):
        d.mkdir(parents=True, exist_ok=True)

    w, h = target.width, target.height
    mockup = active_ir.mockup_image or render_ir_mockup(active_ir, target_shape_mask=target)
    mockup_path = out_dir / "mockup.png"
    mockup.save(mockup_path)
    mockup.save(drawable_dir / "preview.png")

    aod_mockup_path: Optional[Path] = None
    if aod_ir is not None:
        aod_mockup = aod_ir.mockup_image or render_ir_mockup(aod_ir, target_shape_mask=target)
        aod_mockup_path = out_dir / "mockup_aod.png"
        aod_mockup.save(aod_mockup_path)

    # Build `res/raw/watchface.xml`
    wf_root = ET.Element("WatchFace", {"width": str(w), "height": str(h)})
    meta_el = ET.SubElement(wf_root, "Metadata", {"key": "CLOCK_TYPE", "value": "ANALOG" if active_ir.has_analog_hands else "DIGITAL"})
    _ = meta_el
    bitmap_fonts_el = ET.SubElement(wf_root, "BitmapFonts")
    scene_el = ET.SubElement(wf_root, "Scene", {"backgroundColor": "#ff000000"})

    act_group = ET.SubElement(
        scene_el,
        "Group",
        {"name": "active_group", "x": "0", "y": "0", "width": str(w), "height": str(h), "alpha": "255"},
    )
    if aod_ir is not None:
        ET.SubElement(act_group, "Variant", {"mode": "AMBIENT", "target": "alpha", "value": "0"})
    _populate_wff_group(act_group, bitmap_fonts_el, active_ir, drawable_dir, "act", w, h)

    if aod_ir is not None:
        amb_group = ET.SubElement(
            scene_el,
            "Group",
            {"name": "ambient_group", "x": "0", "y": "0", "width": str(w), "height": str(h), "alpha": "0"},
        )
        ET.SubElement(amb_group, "Variant", {"mode": "AMBIENT", "target": "alpha", "value": "255"})
        _populate_wff_group(amb_group, bitmap_fonts_el, aod_ir, drawable_dir, "aod", w, h)

    if len(bitmap_fonts_el) == 0:
        wf_root.remove(bitmap_fonts_el)

    pretty_wf = minidom.parseString(ET.tostring(wf_root, encoding="utf-8")).toprettyxml(
        indent="  ", encoding="utf-8"
    ).decode("utf-8")
    (raw_dir / "watchface.xml").write_text(pretty_wf, encoding="utf-8")

    # Supporting Android codeless WFF files
    label = active_ir.title if active_ir.lang == "en" else f"{active_ir.title} (TR)"
    (values_dir / "strings.xml").write_text(
        f'<?xml version="1.0" encoding="utf-8"?>\n<resources>\n  <string name="wf_name">{label}</string>\n</resources>\n',
        encoding="utf-8",
    )
    (xml_dir / "watch_face_info.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<WatchFaceInfo>\n'
        '  <Preview value="@drawable/preview" />\n'
        '  <Editable value="false" />\n'
        '</WatchFaceInfo>\n',
        encoding="utf-8",
    )
    (proj_dir / "app" / "src" / "main" / "AndroidManifest.xml").write_text(
        f'<?xml version="1.0" encoding="utf-8"?>\n'
        f'<manifest xmlns:android="http://schemas.android.com/apk/res/android"\n'
        f'    package="{java_pkg}"\n'
        f'    android:versionCode="1"\n'
        f'    android:versionName="1.0.0">\n'
        f'  <uses-feature android:name="android.hardware.type.watch" />\n'
        f'  <uses-sdk android:minSdkVersion="33" android:targetSdkVersion="34" />\n'
        f'  <application\n'
        f'      android:label="@string/wf_name"\n'
        f'      android:hasCode="false">\n'
        f'    <meta-data\n'
        f'        android:name="com.google.wear.watchface.format.version"\n'
        f'        android:value="1" />\n'
        f'    <meta-data\n'
        f'        android:name="com.google.android.wearable.standalone"\n'
        f'        android:value="true" />\n'
        f'    <property\n'
        f'        android:name="com.google.wear.watchface.format.publisher"\n'
        f'        android:value="Klokfaces" />\n'
        f'    <meta-data\n'
        f'        android:name="android.service.wallpaper.square_mode"\n'
        f'        android:value="false" />\n'
        f'    <property\n'
        f'        android:name="android.wear.watchface.info"\n'
        f'        android:resource="@xml/watch_face_info" />\n'
        f'  </application>\n'
        f'</manifest>\n',
        encoding="utf-8",
    )

    (proj_dir / "settings.gradle.kts").write_text(
        f'rootProject.name = "klokfaces-{active_ir.slug}"\ninclude(":app")\n',
        encoding="utf-8",
    )
    (proj_dir / "app" / "build.gradle.kts").write_text(
        f'plugins {{ id("com.android.application") }}\n'
        f'android {{\n'
        f'  namespace = "{java_pkg}"\n'
        f'  compileSdk = 34\n'
        f'  defaultConfig {{\n'
        f'    applicationId = "{java_pkg}"\n'
        f'    minSdk = 33\n'
        f'    targetSdk = 34\n'
        f'    versionCode = 1\n'
        f'    versionName = "1.0.0"\n'
        f'  }}\n'
        f'}}\n',
        encoding="utf-8",
    )

    # Zero-Gradle fast-path APK packager using Android SDK build-tools (`aapt2` + `apksigner`)!
    build_sh = (
        "#!/usr/bin/env bash\n"
        "# Build & self-sign this codeless Wear OS Watch Face Format APK in ~1s without Play Store!\n"
        "set -euo pipefail\n"
        'SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Library/Android/sdk}}"\n'
        'BT_DIR="$(ls -d "$SDK/build-tools/"* 2>/dev/null | sort -V | tail -n 1)"\n'
        'ANDROID_JAR="$(ls "$SDK/platforms/"android-3*/android.jar 2>/dev/null | sort -V | tail -n 1)"\n'
        'if [ -z "$BT_DIR" ] || [ -z "$ANDROID_JAR" ]; then\n'
        '  echo "Install Android SDK build-tools & platform 34 (or open this folder in Android Studio)."\n'
        '  exit 1\n'
        'fi\n'
        'mkdir -p build\n'
        '"$BT_DIR/aapt2" compile --dir app/src/main/res -o build/res.zip\n'
        f'"$BT_DIR/aapt2" link -o build/{active_ir.slug}_unsigned.apk -I "$ANDROID_JAR" \\\n'
        '  --manifest app/src/main/AndroidManifest.xml build/res.zip --auto-add-overlay\n'
        '"$BT_DIR/zipalign" -f 4 '
        f'build/{active_ir.slug}_unsigned.apk build/{active_ir.slug}.apk\n'
        'KS="build/local_debug.keystore"\n'
        'if [ ! -f "$KS" ]; then\n'
        '  keytool -genkeypair -v -keystore "$KS" -storepass android -alias androiddebugkey \\\n'
        '    -keypass android -keyalg RSA -keysize 2048 -validity 10000 \\\n'
        '    -dname "CN=Klokfaces,O=Local,C=TR"\n'
        'fi\n'
        f'"$BT_DIR/apksigner" sign --ks "$KS" --ks-pass pass:android build/{active_ir.slug}.apk\n'
        f'echo "Built self-signed APK -> build/{active_ir.slug}.apk"\n'
        f'echo "Sideload over Wi-Fi: adb install -r build/{active_ir.slug}.apk"\n'
    )
    build_sh_path = proj_dir / "build_apk.sh"
    build_sh_path.write_text(build_sh, encoding="utf-8")
    build_sh_path.chmod(0o755)

    zip_path = out_dir / f"{active_ir.slug}_{active_ir.lang}_{target.id}.wff.zip"
    zip_directory(proj_dir, zip_path)

    return ExportResult(
        face_slug=active_ir.slug,
        face_title=active_ir.title,
        lang=active_ir.lang,
        target_id=target.id,
        target_model=target.model,
        exporter="wear-os-wff",
        delivery_tier=target.delivery_tier,
        package_path=zip_path,
        project_dir=proj_dir,
        mockup_path=mockup_path,
        aod_mockup_path=aod_mockup_path,
        package_size_bytes=zip_path.stat().st_size,
    )
