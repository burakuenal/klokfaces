"""
AsteroidOS Open-Source Linux Watchface Exporter (`asteroidos`, `.asteroid.zip`).

Outputs a zero-compile QtQuick/QML declarative watchface bundle matching
`/usr/share/asteroid-launcher/watchfaces/` + `watchfaces-img/{slug}/`, plus
an `install_adb.sh` script for instant zero-account deployment over USB/Wi-Fi ADB.
"""

from __future__ import annotations

import os
import shutil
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
from klokfaces.exporters.base import ExportResult, register_exporter, zip_directory


def _dominant_hex(im: Image.Image) -> str:
    arr = np.asarray(im.convert("RGBA"))
    mask = arr[:, :, 3] > 64
    if not mask.any():
        return "#FFFFFF"
    rgb = np.median(arr[mask, :3], axis=0).astype(int)
    return f"#{int(rgb[0]):02X}{int(rgb[1]):02X}{int(rgb[2]):02X}"


def _build_qml(
    active_ir: KlokFaceIR,
    aod_ir: Optional[KlokFaceIR],
    img_dir: Path,
    slug: str,
    target: TargetDeviceProfile,
) -> str:
    w, h = target.width, target.height
    img_prefix = f"../watchfaces-img/{slug}/"

    # Flatten static dial active (+ AOD if available)
    dial_act = Image.new("RGBA", (w, h), active_ir.background_color)
    for layer in active_ir.layers:
        if isinstance(layer, StaticLayer):
            dial_act.alpha_composite(layer.image, (layer.x, layer.y))
        elif isinstance(layer, RotationalMaskLayer):
            dial_act.alpha_composite(layer.background, (layer.x, layer.y))
    dial_act.save(img_dir / "dial.png")

    has_aod = aod_ir is not None and target.aod_supported
    if has_aod and aod_ir is not None:
        dial_aod = Image.new("RGBA", (w, h), (0, 0, 0, 255))
        for layer in aod_ir.layers:
            if isinstance(layer, StaticLayer):
                dial_aod.alpha_composite(layer.image, (layer.x, layer.y))
        dial_aod.save(img_dir / "dial_aod.png")

    # Check whether any SECOND sprite animation layer is present (12 fps QML Timer)
    anim_max_frames = max(
        (len(l.frames) for l in active_ir.layers if isinstance(l, ImageListLayer) and l.source == DataSource.SECOND and len(l.frames) >= 2),
        default=0,
    )
    timer_block = ""
    if anim_max_frames >= 2:
        timer_block = (
            "    property int animTick: 0\n\n"
            "    Timer {\n"
            "        id: animTimer\n"
            "        interval: 83\n"
            "        running: !displayAmbient\n"
            "        repeat: true\n"
            f"        onTriggered: animTick = (animTick + 1) % {anim_max_frames}\n"
            "    }\n\n"
        )

    items: list[str] = [
        "    Image {",
        "        id: dialBg",
        "        anchors.fill: parent",
        f'        source: displayAmbient && {"true" if has_aod else "false"} ? "{img_prefix}dial_aod.png" : "{img_prefix}dial.png"',
        "        smooth: true",
        "    }",
    ]

    # Dynamic ImageListLayer sprites (hourly/daily/weekday color-shifting dials & overlays)
    aod_lists: dict[tuple[str, DataSource], ImageListLayer] = {
        (l.name, l.source): l
        for l in (aod_ir.layers if (has_aod and aod_ir) else [])
        if isinstance(l, ImageListLayer) and l.frames
    }
    for idx, layer in enumerate(active_ir.layers):
        if not isinstance(layer, ImageListLayer) or not layer.frames:
            continue
        n_fr = len(layer.frames)
        for fi, fim in enumerate(layer.frames):
            fim.save(img_dir / f"list_{idx}_f{fi}.png")
        aod_match = aod_lists.get((layer.name, layer.source))
        has_list_aod = aod_match is not None and len(aod_match.frames) == n_fr
        if has_list_aod and aod_match is not None:
            for fi, afim in enumerate(aod_match.frames):
                afim.save(img_dir / f"list_{idx}_f{fi}_aod.png")
        vis_line = ""
        if layer.source == DataSource.SECOND and n_fr >= 2:
            src_expr = f'"{img_prefix}list_{idx}_f" + (animTick % {n_fr}) + ".png"'
            vis_line = "        visible: !displayAmbient\n"
        elif layer.source == DataSource.HOUR:
            idx_expr = f"(wallClock.time.getHours() % {n_fr})"
            src_expr = (
                f'"{img_prefix}list_{idx}_f" + {idx_expr} + (displayAmbient ? "_aod.png" : ".png")'
                if has_list_aod
                else f'"{img_prefix}list_{idx}_f" + {idx_expr} + ".png"'
            )
        elif layer.source == DataSource.WEEKDAY:
            idx_expr = f"(wallClock.time.getDay() % {n_fr})"
            src_expr = (
                f'"{img_prefix}list_{idx}_f" + {idx_expr} + (displayAmbient ? "_aod.png" : ".png")'
                if has_list_aod
                else f'"{img_prefix}list_{idx}_f" + {idx_expr} + ".png"'
            )
        elif layer.source == DataSource.DAY:
            if layer.values_ranges and len(layer.values_ranges) == n_fr and layer.values_ranges == list(range(1, n_fr + 1)):
                idx_expr = f"Math.min({n_fr - 1}, Math.max(0, wallClock.time.getDate() - 1))"
            elif layer.values_ranges:
                vr_js = ", ".join(str(v) for v in layer.values_ranges)
                idx_expr = (
                    f"(function() {{ var d = wallClock.time.getDate(); var vr = [{vr_js}]; "
                    f"for (var i = 0; i < vr.length; i++) {{ if (d <= vr[i]) return Math.min(i, {n_fr - 1}); }} "
                    f"return {n_fr - 1}; }})()"
                )
            else:
                idx_expr = f"((Math.max(1, wallClock.time.getDate()) - 1) % {n_fr})"
            src_expr = (
                f'"{img_prefix}list_{idx}_f" + {idx_expr} + (displayAmbient ? "_aod.png" : ".png")'
                if has_list_aod
                else f'"{img_prefix}list_{idx}_f" + {idx_expr} + ".png"'
            )
        else:
            src_expr = f'"{img_prefix}list_{idx}_f0.png"'
        items.append(
            f"    Image {{\n"
            f"        id: list_{idx}\n"
            f"        x: {layer.x}; y: {layer.y}; width: {layer.width}; height: {layer.height}\n"
            f"        source: {src_expr}\n"
            f"{vis_line}"
            f"        smooth: true\n"
            f"    }}"
        )

    # Digital readouts
    for idx, layer in enumerate(active_ir.layers):
        if isinstance(layer, DigitalNumberLayer) and layer.digits:
            col = _dominant_hex(layer.digits[min(8, len(layer.digits) - 1)])
            fsize = max(12, int(round(layer.glyph_height * 0.88)))
            box_w = layer.glyph_width * layer.max_digits + 8
            tx = layer.x if layer.align == TextAlign.LEFT else (layer.x - box_w // 2 if layer.align == TextAlign.CENTER else layer.x - box_w)
            h_align = "Text.AlignLeft" if layer.align == TextAlign.LEFT else ("Text.AlignHCenter" if layer.align == TextAlign.CENTER else "Text.AlignRight")
            expr_map = {
                DataSource.HOUR: 'Qt.formatDateTime(wallClock.time, "hh")',
                DataSource.MINUTE: 'Qt.formatDateTime(wallClock.time, "mm")',
                DataSource.SECOND: 'Qt.formatDateTime(wallClock.time, "ss")',
                DataSource.DAY: 'Qt.formatDateTime(wallClock.time, "dd")',
                DataSource.MONTH: 'Qt.formatDateTime(wallClock.time, "MM")',
                DataSource.BATTERY: 'batteryChargePercentage.percent + "%"',
            }
            text_expr = expr_map.get(layer.source, 'Qt.formatDateTime(wallClock.time, "hh:mm")')
            vis = "        visible: !displayAmbient\n" if layer.source == DataSource.SECOND else ""
            items.append(
                f"    Text {{\n"
                f"        x: {tx}; y: {layer.y}; width: {box_w}; height: {layer.glyph_height}\n"
                f"        horizontalAlignment: {h_align}\n"
                f'        color: "{col}"\n'
                f"        font.pixelSize: {fsize}\n"
                f"        text: {text_expr}\n"
                f"{vis}"
                f"    }}"
            )

    # Analog hands with exact pivot rotation
    hand_angles = {
        DataSource.HOUR: "(wallClock.time.getHours() % 12) * 30 + wallClock.time.getMinutes() * 0.5",
        DataSource.MINUTE: "wallClock.time.getMinutes() * 6 + wallClock.time.getSeconds() * 0.1",
        DataSource.SECOND: "wallClock.time.getSeconds() * 6",
    }
    aod_hands = {l.source: l for l in (aod_ir.layers if (has_aod and aod_ir) else []) if isinstance(l, AnalogHandLayer)}

    for idx, layer in enumerate(active_ir.layers):
        if not isinstance(layer, AnalogHandLayer):
            continue
        ang_expr = hand_angles.get(layer.source)
        if not ang_expr:
            continue
        fn = f"hand_{layer.source.value}_{idx}.png"
        layer.image.save(img_dir / fn)
        src_expr = f'"{img_prefix}{fn}"'
        if layer.source in aod_hands:
            afn = f"hand_{layer.source.value}_{idx}_aod.png"
            aod_hands[layer.source].image.save(img_dir / afn)
            src_expr = f'displayAmbient ? "{img_prefix}{afn}" : "{img_prefix}{fn}"'
        vis_line = "        visible: !displayAmbient\n" if layer.source == DataSource.SECOND else ""
        items.append(
            f"    Image {{\n"
            f"        id: hand_{layer.source.value}_{idx}\n"
            f"        x: {layer.center_x - layer.pivot_x}\n"
            f"        y: {layer.center_y - layer.pivot_y}\n"
            f"        source: {src_expr}\n"
            f"        smooth: true\n"
            f"{vis_line}"
            f"        transform: Rotation {{\n"
            f"            origin.x: {layer.pivot_x}\n"
            f"            origin.y: {layer.pivot_y}\n"
            f"            angle: {ang_expr}\n"
            f"        }}\n"
            f"    }}"
        )

    body = "\n\n".join(items)
    return (
        f"// Klokfaces {active_ir.title} ({active_ir.lang.upper()}) — AsteroidOS QML Watchface\n"
        "import QtQuick 2.9\n\n"
        "Item {\n"
        f"    width: {w}\n"
        f"    height: {h}\n\n"
        f"{timer_block}"
        f"{body}\n"
        "}\n"
    )


@register_exporter("asteroidos")
def export_asteroidos(
    active_ir: KlokFaceIR,
    aod_ir: Optional[KlokFaceIR],
    target: TargetDeviceProfile,
    out_dir: Path,
) -> ExportResult:
    if out_dir.exists():
        shutil.rmtree(out_dir)

    proj_dir = out_dir / "asteroid_src"
    slug_id = f"klokfaces-{active_ir.slug.replace('_', '-')}-{active_ir.lang}"
    qml_dir = proj_dir / "usr" / "share" / "asteroid-launcher" / "watchfaces"
    img_dir = proj_dir / "usr" / "share" / "asteroid-launcher" / "watchfaces-img" / slug_id
    qml_dir.mkdir(parents=True, exist_ok=True)
    img_dir.mkdir(parents=True, exist_ok=True)

    mockup = active_ir.mockup_image or render_ir_mockup(active_ir, target_shape_mask=target)
    mockup_path = out_dir / "mockup.png"
    mockup.save(mockup_path)

    aod_mockup_path: Optional[Path] = None
    if aod_ir is not None and target.aod_supported:
        aod_mock = aod_ir.mockup_image or render_ir_mockup(aod_ir, target_shape_mask=target)
        aod_mockup_path = out_dir / "mockup_aod.png"
        aod_mock.save(aod_mockup_path)

    qml_src = _build_qml(active_ir, aod_ir, img_dir, slug_id, target)
    (qml_dir / f"{slug_id}.qml").write_text(qml_src, encoding="utf-8")

    install_sh = (
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "adb push usr /usr\n"
        "adb shell 'systemctl --user restart asteroid-launcher || killall asteroid-launcher'\n"
        f"echo 'Installed {slug_id}.qml to AsteroidOS watch (zero compile, zero account).'\n"
    )
    sh_path = proj_dir / "install_adb.sh"
    sh_path.write_text(install_sh, encoding="utf-8")
    os.chmod(sh_path, 0o755)

    zip_path = out_dir / f"{active_ir.slug}_{active_ir.lang}_{target.id}.asteroid.zip"
    zip_directory(proj_dir, zip_path)

    return ExportResult(
        face_slug=active_ir.slug,
        face_title=active_ir.title,
        lang=active_ir.lang,
        target_id=target.id,
        target_model=target.model,
        exporter="asteroidos",
        delivery_tier=target.delivery_tier,
        package_path=zip_path,
        project_dir=proj_dir,
        mockup_path=mockup_path,
        aod_mockup_path=aod_mockup_path,
        package_size_bytes=zip_path.stat().st_size,
        notes=[f"Zero-compile QtQuick 2.9 QML ({slug_id}.qml)"],
    )
