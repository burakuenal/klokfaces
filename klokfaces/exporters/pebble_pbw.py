"""
PebbleOS / Core Devices Watchface Project Exporter (`pebble-pbw`).

Generates a ready-to-build Pebble SDK 4 watchface project (`package.json`, `wscript`,
`src/c/main.c`, 64-color RGB222 quantized `resources/images/dial.png`, and `build_pbw.sh`)
supporting Pebble Time, Time Steel, Time Round, Pebble 2, Time 2, Core 2 Duo, and
Core Time 2 directly via Rebble / Core / Gadgetbridge.
"""

from __future__ import annotations

import json
import os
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
)
from klokfaces.core.layout import SAMPLE_VALUES, render_ir_mockup
from klokfaces.exporters.base import ExportResult, register_exporter, zip_directory


def _quantize_pebble_64(im: Image.Image) -> Image.Image:
    """Quantize RGBA image channels cleanly to Pebble's exact 64-color RGB222 palette."""
    arr = np.asarray(im.convert("RGBA")).astype(np.float32)
    rgb_q = np.clip(np.round(arr[:, :, :3] / 85.0) * 85.0, 0, 255).astype(np.uint8)
    alpha = np.where(arr[:, :, 3] >= 128, 255, 0).astype(np.uint8)
    out = np.dstack([rgb_q, alpha])
    return Image.fromarray(out, mode="RGBA")


def _dominant_pebble_rgb_hex(im: Image.Image) -> str:
    q = _quantize_pebble_64(im)
    arr = np.asarray(q)
    mask = arr[:, :, 3] > 128
    if not mask.any():
        return "0xFFFFFF"
    rgb = np.median(arr[mask, :3], axis=0).astype(int)
    return f"0x{int(rgb[0]):02X}{int(rgb[1]):02X}{int(rgb[2]):02X}"


def _pick_sample_frame_idx(layer: ImageListLayer) -> int:
    val = SAMPLE_VALUES.get(layer.source, 0)
    if layer.values_ranges:
        for ri, upper in enumerate(layer.values_ranges):
            if val <= upper:
                return min(ri, len(layer.frames) - 1)
        return len(layer.frames) - 1
    return val % len(layer.frames)


def _build_main_c(active_ir: KlokFaceIR, target: TargetDeviceProfile, dyn_dial_mode: Optional[str] = None, dyn_dial_count: int = 0) -> str:
    w, h = target.width, target.height
    hands = {l.source: l for l in active_ir.layers if isinstance(l, AnalogHandLayer)}
    dig_layers = [l for l in active_ir.layers if isinstance(l, DigitalNumberLayer)]

    cx, cy = w // 2, h // 2
    r_base = min(w, h) // 2 - 8
    hr_len = max(16, int(round(hands[DataSource.HOUR].pivot_y * 0.92))) if DataSource.HOUR in hands else int(r_base * 0.56)
    mn_len = max(22, int(round(hands[DataSource.MINUTE].pivot_y * 0.94))) if DataSource.MINUTE in hands else int(r_base * 0.80)
    sc_len = max(24, int(round(hands[DataSource.SECOND].pivot_y * 0.94))) if DataSource.SECOND in hands else int(r_base * 0.85)
    hr_col = _dominant_pebble_rgb_hex(hands[DataSource.HOUR].image) if DataSource.HOUR in hands else "0xFFFFFF"
    mn_col = _dominant_pebble_rgb_hex(hands[DataSource.MINUTE].image) if DataSource.MINUTE in hands else "0xFFFFFF"
    sc_col = _dominant_pebble_rgb_hex(hands[DataSource.SECOND].image) if DataSource.SECOND in hands else "0xFF5500"

    has_analog = bool(hands)
    has_digital = any(l.source in (DataSource.HOUR, DataSource.MINUTE) for l in dig_layers)

    draw_hands_block = ""
    if has_analog:
        draw_hands_block = f"""
static void draw_hand(GContext *ctx, int cx, int cy, int32_t angle, int length, int width, GColor color) {{
  GPoint tip = {{
    .x = (int16_t)(sin_lookup(angle) * length / TRIG_MAX_RATIO) + cx,
    .y = (int16_t)(-cos_lookup(angle) * length / TRIG_MAX_RATIO) + cy
  }};
  graphics_context_set_stroke_color(ctx, color);
  graphics_context_set_stroke_width(ctx, width);
  graphics_draw_line(ctx, GPoint(cx, cy), tip);
}}

static void hands_update_proc(Layer *layer, GContext *ctx) {{
  time_t now = time(NULL);
  struct tm *t = localtime(&now);
  int32_t hr_angle = (TRIG_MAX_ANGLE * (((t->tm_hour % 12) * 6) + (t->tm_min / 10))) / (12 * 6);
  int32_t mn_angle = (TRIG_MAX_ANGLE * t->tm_min) / 60;
  draw_hand(ctx, {cx}, {cy}, hr_angle, {hr_len}, 4, GColorFromHEX({hr_col}));
  draw_hand(ctx, {cx}, {cy}, mn_angle, {mn_len}, 3, GColorFromHEX({mn_col}));
  {"int32_t sc_angle = (TRIG_MAX_ANGLE * t->tm_sec) / 60; draw_hand(ctx, " + str(hands[DataSource.SECOND].center_x) + ", " + str(hands[DataSource.SECOND].center_y) + ", sc_angle, " + str(sc_len) + ", 1, GColorFromHEX(" + sc_col + "));" if DataSource.SECOND in hands else ""}
  graphics_context_set_fill_color(ctx, GColorFromHEX({mn_col}));
  graphics_fill_circle(ctx, GPoint({cx}, {cy}), 4);
}}
"""

    digital_init_block = ""
    digital_update_block = ""
    digital_deinit_block = ""
    if has_digital:
        fg_hex = _dominant_pebble_rgb_hex(dig_layers[0].digits[min(8, len(dig_layers[0].digits) - 1)]) if dig_layers and dig_layers[0].digits else "0xFFFFFF"
        digital_init_block = f"""
  s_time_layer = text_layer_create(GRect(0, {max(8, h // 2 - 22)}, {w}, 44));
  text_layer_set_background_color(s_time_layer, GColorClear);
  text_layer_set_text_color(s_time_layer, GColorFromHEX({fg_hex}));
  text_layer_set_font(s_time_layer, fonts_get_system_font(FONT_KEY_BITHAM_30_BLACK));
  text_layer_set_text_alignment(s_time_layer, GTextAlignmentCenter);
  layer_add_child(window_layer, text_layer_get_layer(s_time_layer));
"""
        digital_update_block = """
  static char s_time_buf[8];
  strftime(s_time_buf, sizeof(s_time_buf), clock_is_24h_style() ? "%H:%M" : "%I:%M", tick_time);
  text_layer_set_text(s_time_layer, s_time_buf);
"""
        digital_deinit_block = "  text_layer_destroy(s_time_layer);"

    batt_y = h - 22
    tick_unit = "SECOND_UNIT" if DataSource.SECOND in hands else "MINUTE_UNIT"

    return f"""// Klokfaces {active_ir.title} ({active_ir.lang.upper()}) — PebbleOS / Core Devices Watchface
#include <pebble.h>

static Window *s_window;
static BitmapLayer *s_dial_layer;
static GBitmap *s_dial_bitmap;
{"static int s_cur_dial_idx = -1;" if dyn_dial_mode else ""}
{"static Layer *s_hands_layer;" if has_analog else ""}
{"static TextLayer *s_time_layer;" if has_digital else ""}
static TextLayer *s_batt_layer;
static char s_batt_buf[8];

{draw_hands_block}

static void update_time(struct tm *tick_time) {{
{
    (
        "  int dial_idx = " + ("(tick_time->tm_hour % " + str(dyn_dial_count) + ")" if dyn_dial_mode == "hour" else "(tick_time->tm_wday % " + str(dyn_dial_count) + ")") + ";\n"
        "  if (dial_idx != s_cur_dial_idx && s_dial_layer) {\n"
        "    static const uint32_t s_dial_ids[] = {" + ", ".join(f"RESOURCE_ID_IMAGE_DIAL_{i}" for i in range(dyn_dial_count)) + "};\n"
        "    s_cur_dial_idx = dial_idx;\n"
        "    if (s_dial_bitmap) gbitmap_destroy(s_dial_bitmap);\n"
        "    s_dial_bitmap = gbitmap_create_with_resource(s_dial_ids[dial_idx]);\n"
        "    bitmap_layer_set_bitmap(s_dial_layer, s_dial_bitmap);\n"
        "  }\n"
    )
    if dyn_dial_mode and dyn_dial_count > 0
    else ""
}{digital_update_block}
{"  layer_mark_dirty(s_hands_layer);" if has_analog else ""}
}}

static void tick_handler(struct tm *tick_time, TimeUnits units_changed) {{
  update_time(tick_time);
}}

static void battery_handler(BatteryChargeState state) {{
  snprintf(s_batt_buf, sizeof(s_batt_buf), "%d%%", state.charge_percent);
  text_layer_set_text(s_batt_layer, s_batt_buf);
}}

static void window_load(Window *window) {{
  Layer *window_layer = window_get_root_layer(window);
  GRect bounds = layer_get_bounds(window_layer);

  s_dial_bitmap = gbitmap_create_with_resource(RESOURCE_ID_IMAGE_DIAL);
  s_dial_layer = bitmap_layer_create(bounds);
  bitmap_layer_set_bitmap(s_dial_layer, s_dial_bitmap);
  layer_add_child(window_layer, bitmap_layer_get_layer(s_dial_layer));
{digital_init_block}
{"  s_hands_layer = layer_create(bounds); layer_set_update_proc(s_hands_layer, hands_update_proc); layer_add_child(window_layer, s_hands_layer);" if has_analog else ""}

  s_batt_layer = text_layer_create(GRect(0, {batt_y}, {w}, 18));
  text_layer_set_background_color(s_batt_layer, GColorClear);
  text_layer_set_text_color(s_batt_layer, GColorWhite);
  text_layer_set_font(s_batt_layer, fonts_get_system_font(FONT_KEY_GOTHIC_14));
  text_layer_set_text_alignment(s_batt_layer, GTextAlignmentCenter);
  layer_add_child(window_layer, text_layer_get_layer(s_batt_layer));
  battery_handler(battery_state_service_peek());
}}

static void window_unload(Window *window) {{
  text_layer_destroy(s_batt_layer);
{digital_deinit_block}
{"  layer_destroy(s_hands_layer);" if has_analog else ""}
  bitmap_layer_destroy(s_dial_layer);
  gbitmap_destroy(s_dial_bitmap);
}}

static void init(void) {{
  s_window = window_create();
  window_set_background_color(s_window, GColorBlack);
  window_set_window_handlers(s_window, (WindowHandlers) {{
    .load = window_load,
    .unload = window_unload
  }});
  window_stack_push(s_window, true);
  time_t now = time(NULL);
  update_time(localtime(&now));
  tick_timer_service_subscribe({tick_unit}, tick_handler);
  battery_state_service_subscribe(battery_handler);
}}

static void deinit(void) {{
  tick_timer_service_unsubscribe();
  battery_state_service_unsubscribe();
  window_destroy(s_window);
}}

int main(void) {{
  init();
  app_event_loop();
  deinit();
}}
"""


@register_exporter("pebble-pbw")
def export_pebble_pbw(
    active_ir: KlokFaceIR,
    aod_ir: Optional[KlokFaceIR],
    target: TargetDeviceProfile,
    out_dir: Path,
) -> ExportResult:
    if out_dir.exists():
        shutil.rmtree(out_dir)

    proj_dir = out_dir / f"pebble_{active_ir.slug}_{active_ir.lang}"
    img_dir = proj_dir / "resources" / "images"
    c_dir = proj_dir / "src" / "c"
    img_dir.mkdir(parents=True, exist_ok=True)
    c_dir.mkdir(parents=True, exist_ok=True)

    w, h = target.width, target.height
    mockup = active_ir.mockup_image or render_ir_mockup(active_ir, target_shape_mask=target)
    mockup_path = out_dir / "mockup.png"
    mockup.save(mockup_path)

    # Flatten static dial (+ canonical ImageListLayer sample frames) & quantize to exact 64-color Pebble RGB222 palette
    dial = Image.new("RGBA", (w, h), active_ir.background_color)
    media = [
        {
            "type": "bitmap",
            "name": "IMAGE_DIAL",
            "file": "images/dial.png",
        }
    ]
    dyn_dial_mode: Optional[str] = None
    dyn_dial_count = 0
    for layer in active_ir.layers:
        if isinstance(layer, StaticLayer):
            dial.alpha_composite(layer.image, (layer.x, layer.y))
        elif isinstance(layer, RotationalMaskLayer):
            dial.alpha_composite(layer.background, (layer.x, layer.y))
        elif isinstance(layer, ImageListLayer) and layer.frames:
            is_full = layer.width >= w * 0.8 and layer.height >= h * 0.8
            if is_full and layer.source == DataSource.HOUR and len(layer.frames) == 12 and dyn_dial_mode is None:
                for fi, fim in enumerate(layer.frames):
                    fname = f"dial_{fi}.png"
                    _quantize_pebble_64(fim).save(img_dir / fname)
                    media.append({"type": "bitmap", "name": f"IMAGE_DIAL_{fi}", "file": f"images/{fname}"})
                dyn_dial_mode = "hour"
                dyn_dial_count = 12
            elif is_full and layer.source == DataSource.DAY and dyn_dial_mode is None:
                n_fr = len(layer.frames)
                pick_indices = [round(i * (n_fr - 1) / 6.0) for i in range(7)] if n_fr >= 7 else list(range(n_fr))
                for fi, src_i in enumerate(pick_indices):
                    fname = f"dial_{fi}.png"
                    _quantize_pebble_64(layer.frames[src_i]).save(img_dir / fname)
                    media.append({"type": "bitmap", "name": f"IMAGE_DIAL_{fi}", "file": f"images/{fname}"})
                dyn_dial_mode = "weekday"
                dyn_dial_count = len(pick_indices)
            dial.alpha_composite(layer.frames[_pick_sample_frame_idx(layer)], (layer.x, layer.y))
    dial_q = _quantize_pebble_64(dial)
    dial_q.save(img_dir / "dial.png")
    for idx, layer in enumerate(active_ir.layers):
        if isinstance(layer, AnalogHandLayer):
            hname = f"hand_{layer.source.value}_{idx}.png"
            _quantize_pebble_64(layer.image).save(img_dir / hname)
            media.append(
                {
                    "type": "bitmap",
                    "name": f"IMAGE_HAND_{layer.source.value.upper()}",
                    "file": f"images/{hname}",
                }
            )

    platforms = list(target.exporter_params.get("pebble_platforms", ["basalt"]))
    pkg_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"klokfaces.pebble.{active_ir.slug}.{active_ir.lang}.{target.id}"))
    short_name = re.sub(r"[^A-Za-z0-9 ]", "", active_ir.title)[:16] or "Klokface"
    pkg_json = {
        "name": f"klokfaces-{active_ir.slug.replace('_', '-')}-{active_ir.lang}",
        "author": "Klokfaces",
        "version": "1.0.0",
        "keywords": ["pebble-app", "watchface"],
        "private": True,
        "dependencies": {},
        "pebble": {
            "displayName": short_name,
            "uuid": pkg_uuid,
            "sdkVersion": "3",
            "enableMultiJS": False,
            "targetPlatforms": platforms,
            "watchapp": {"watchface": True},
            "messageKeys": {},
            "resources": {"media": media},
        },
    }
    (proj_dir / "package.json").write_text(json.dumps(pkg_json, indent=2), encoding="utf-8")

    wscript = """# Standard Pebble WAF build script generated by Klokfaces
import os.path

top = '.'
out = 'build'

def options(ctx):
    ctx.load('pebble_sdk')

def configure(ctx):
    ctx.load('pebble_sdk')

def build(ctx):
    ctx.load('pebble_sdk')
    binaries = []
    for p in ctx.env.TARGET_PLATFORMS:
        ctx.set_env(ctx.all_envs[p])
        ctx.set_group(ctx.env.PLATFORM_NAME)
        app_elf = '{}/pebble-app.elf'.format(ctx.env.BUILD_DIR)
        ctx.pbl_program(source=ctx.path.ant_glob('src/c/**/*.c'), target=app_elf)
        binaries.append({'platform': p, 'app_elf': app_elf})
    ctx.set_group('bundle')
    ctx.pbl_bundle(binaries=binaries, js=ctx.path.ant_glob(['src/pkjs/**/*.js']))
"""
    (proj_dir / "wscript").write_text(wscript, encoding="utf-8")
    (c_dir / "main.c").write_text(_build_main_c(active_ir, target, dyn_dial_mode=dyn_dial_mode, dyn_dial_count=dyn_dial_count), encoding="utf-8")

    build_sh = (
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "echo '[Klokfaces] Building Pebble .pbw bundle ...'\n"
        "if ! command -v pebble >/dev/null 2>&1; then\n"
        "  echo 'Install Rebble/Core Pebble SDK (pebble-tool) first: https://developer.repebble.com'\n"
        "  exit 1\n"
        "fi\n"
        "pebble build\n"
        "echo 'Done! Sideload build/*.pbw via Rebble / Core app / Gadgetbridge (zero store account).'\n"
    )
    sh_path = proj_dir / "build_pbw.sh"
    sh_path.write_text(build_sh, encoding="utf-8")
    os.chmod(sh_path, 0o755)

    zip_path = out_dir / f"{active_ir.slug}_{active_ir.lang}_{target.id}.pebble.zip"
    zip_directory(proj_dir, zip_path)

    return ExportResult(
        face_slug=active_ir.slug,
        face_title=active_ir.title,
        lang=active_ir.lang,
        target_id=target.id,
        target_model=target.model,
        exporter="pebble-pbw",
        delivery_tier=target.delivery_tier,
        package_path=zip_path,
        project_dir=proj_dir,
        mockup_path=mockup_path,
        aod_mockup_path=None,
        package_size_bytes=zip_path.stat().st_size,
        notes=[f"Pebble platforms: {', '.join(platforms)} (RGB222 64-color palette)"],
    )
