#!/usr/bin/env python3
"""
End-to-end automated test suite for the Klokfaces Multi-Smartwatch Infrastructure:
  1. Verifies all 95 curated watchfaces (and all 151 EN/TR binaries) decode cleanly into `KlokFaceIR`.
  2. Verifies all 50 target profiles across 12 ecosystems in `devices/registry.json` require zero store/dev accounts.
  3. Verifies zero third-party trademark/brand names appear anywhere in `CURATED_FACES`.
  4. Verifies bezel-safe multi-shape layout (`rect`, `round`, `pill`) & low-OPR (<16%) OLED AOD.
  5. Verifies all 12 store-free exporters produce spec-valid archives for BOTH analog (`bauhaus_white`)
     and digital/telemetry (`retro_film`) watchfaces.
  6. Verifies direct `KlokFaceIR -> .bin` compilation via `miwtool` when `source_path=None`.
  7. Verifies `klokfaces doctor`, static Web Hub (`site/index.html`), 12-ecosystem sheet & Zepp QR generator.
"""

from __future__ import annotations

import json
import plistlib
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np

from klokfaces.cli import main as cli_main
from klokfaces.core.catalog import (
    CURATED_FACES,
    FACES_DIR,
    available_languages_for_face,
    load_device_registry,
    load_face_ir,
)
from klokfaces.core.layout import adapt_face_to_target
from klokfaces.exporters import export_face_for_target
from klokfaces.exporters.base import EXPORTERS
from klokfaces.exporters.miwtool_bin import export_miwtool_bin
from klokfaces.ingest.miwtool_bin import decode_miwtool_bin
from klokfaces.sheets import ALL_ECOSYSTEM_TARGETS, generate_comparison_sheet
from klokfaces.web_hub import build_static_site
from klokfaces.zepp_qr import render_qr_ascii_and_png


class TestKlokfacesInfrastructure(unittest.TestCase):
    def test_registry_is_100_percent_store_and_dev_account_free(self):
        devices = load_device_registry()
        self.assertEqual(len(devices), 50)
        total_models = sum(len(d.compatible_models) for d in devices)
        self.assertGreaterEqual(total_models, 150)
        reg_exporters = {d.exporter for d in devices}
        self.assertEqual(len(reg_exporters), 12)
        for exp in reg_exporters:
            self.assertIn(exp, EXPORTERS, f"Exporter {exp!r} missing from EXPORTERS registry")
        for dev in devices:
            self.assertFalse(dev.store_account_required, f"{dev.id} must not require a store account")
            self.assertFalse(dev.dev_account_required, f"{dev.id} must not require a dev account")
            self.assertEqual(dev.status, "active")

    def test_all_95_faces_and_151_binaries_decode_without_fallbacks(self):
        repo_folders = sorted(p.name for p in FACES_DIR.iterdir() if p.is_dir())
        catalog_slugs = sorted(f.slug for f in CURATED_FACES)
        self.assertEqual(repo_folders, catalog_slugs)
        self.assertEqual(len(CURATED_FACES), 95)
        self.assertNotIn("kinetic_orbit", catalog_slugs)
        self.assertNotIn("casiotr", catalog_slugs)
        self.assertNotIn("takvim", catalog_slugs)
        self.assertNotIn("takvimrenk", catalog_slugs)

        expected_calendars = sorted([
            "calendar_red", "calendar_orange", "calendar_lavender", "calendar_pink",
            "calendar_seafoam", "calendar_sky", "calendar_cyan", "calendar_amber",
            "calendar_green", "calendar_aqua", "calendar_yellow", "calendar_lime",
            "calendar_ice", "calendar_white", "calendar_daily",
        ])
        actual_calendars = sorted(s for s in catalog_slugs if s.startswith("calendar_"))
        self.assertEqual(actual_calendars, expected_calendars)

        # Verify ZERO disallowed third-party brand/trademark tokens appear anywhere in catalog metadata
        forbidden_brands = (
            "claude", "anthropic", "codex", "kodak", "casio",
            "samsung", "chatgpt", "openai", "grok",
            "viceroy", "pebble", "minnie", "disney", "muse",
            "braun", "hermes", "hermès", "real madrid", "realmadrid", "galaxy gear",
        )
        for entry in CURATED_FACES:
            blob = " ".join([
                entry.slug, entry.title, entry.preview_name,
                entry.category, entry.summary_tr, entry.summary_en,
            ]).lower()
            for brand in forbidden_brands:
                self.assertNotIn(brand, blob, f"Forbidden brand {brand!r} found in face {entry.slug!r}")
            self.assertIsNone(
                re.search(r"\bdot(?:[_\s]|$)", blob.replace("polka-dot", "")),
                f"Forbidden brand 'dot' found in face {entry.slug!r}",
            )

        # Verify ONLY the exact 27 user-specified Bauhaus Clock editions exist (13 Daytime + 14 Night Lume)
        expected_bauhaus = sorted([
            "bauhaus_white", "bauhaus_mint", "bauhaus_mist", "bauhaus_navy",
            "bauhaus_green", "bauhaus_cyan", "bauhaus_peach", "bauhaus_yellow",
            "bauhaus_cream", "bauhaus_sage", "bauhaus_lavender", "bauhaus_slate",
            "bauhaus_noir",
            "bauhaus_lume_red", "bauhaus_lume_orange", "bauhaus_lume_lavender",
            "bauhaus_lume_pink", "bauhaus_lume_seafoam", "bauhaus_lume_sky",
            "bauhaus_lume_cyan", "bauhaus_lume_amber", "bauhaus_lume_green",
            "bauhaus_lume_aqua", "bauhaus_lume_yellow", "bauhaus_lume_lime",
            "bauhaus_lume_ice", "bauhaus_lume_white",
            "bauhaus_hourly_dark", "bauhaus_hourly_light",
        ])
        actual_bauhaus = sorted(s for s in catalog_slugs if s.startswith("bauhaus_"))
        self.assertEqual(actual_bauhaus, expected_bauhaus)

        total_variants = 0
        for entry in CURATED_FACES:
            langs = available_languages_for_face(entry.slug)
            self.assertGreaterEqual(len(langs), 1)
            for lg in langs:
                total_variants += 1
                ir = load_face_ir(entry.slug, lang=lg)
                self.assertGreater(len(ir.layers), 0)
                fallbacks = [l.name for l in ir.layers if l.name.startswith("fallback_")]
                self.assertEqual(fallbacks, [], f"Fallback layers found in {entry.slug} ({lg})")
        self.assertEqual(total_variants, 151)

    def test_multi_shape_geometry_and_aod_opr_bounds(self):
        devs = {d.id: d for d in load_device_registry()}
        for slug in (
            "minimal_60", "bauhaus_white", "bauhaus_slate", "bauhaus_noir",
            "bauhaus_lume_cyan", "bauhaus_lume_amber", "bauhaus_lume_white",
            "bauhaus_hourly_dark", "bauhaus_hourly_light",
            "drum_crimson", "drum_gold", "drum_orange", "drum_cyan",
            "drum_day_mint", "drum_day_white", "drum_hourly_dark", "drum_hourly_light",
            "desk_analog", "desk_lcd",
            "retro_film", "terracotta", "azure_sweep", "octopus", "diver_light", "diver_indigo", "silk_ribbon", "utility", "calendar_cyan", "calendar_amber", "calendar_red", "calendar_white", "calendar_daily", "riviera_maritime",
        ):
            src = load_face_ir(slug, lang="tr")
            for tid in ("amazfit-round-466", "xiaomi-redmi-watch-5", "xiaomi-band-8-9"):
                dev = devs[tid]
                act = adapt_face_to_target(src, dev, aod=False)
                self.assertIsNotNone(act.mockup_image)
                self.assertEqual(act.mockup_image.size, (dev.width, dev.height))

                aod = adapt_face_to_target(src, dev, aod=True)
                self.assertIsNotNone(aod.mockup_image)
                arr = np.asarray(aod.mockup_image)[:, :, :3].astype(np.float32) / 255.0
                opr = float(arr.mean()) * 100.0
                self.assertLess(opr, 16.0, f"OLED AOD OPR too high ({opr:.1f}%) on {slug} -> {tid}")

    def test_all_twelve_exporters_produce_spec_valid_packages(self):
        devs = {d.id: d for d in load_device_registry()}
        targets_by_exporter = {
            "miwtool-bin": "xiaomi-redmi-watch-2-lite",
            "zepp-zpk": "amazfit-round-466",
            "huawei-hwt": "huawei-round-466",
            "easyface-fprj": "xiaomi-redmi-watch-4",
            "wear-os-wff": "wear-os-wff-450",
            "watchmaker": "watchmaker-round-512",
            "clockology": "apple-watch-clockology-416x496",
            "garmin-ciq": "garmin-ciq-454",
            "pebble-pbw": "pebble-time-144x168",
            "banglejs": "banglejs-2",
            "asteroidos": "asteroidos-round-400",
            "web-standalone": "web-round-480",
        }
        with tempfile.TemporaryDirectory() as td:
            dist = Path(td)
            for face_slug in ("bauhaus_white", "retro_film"):
                for exporter_name, tid in targets_by_exporter.items():
                    res = export_face_for_target(face_slug, devs[tid], lang="tr", dist_root=dist)
                    self.assertEqual(res.exporter, exporter_name)
                    self.assertTrue(res.package_path.is_file(), f"Missing output for {face_slug} -> {exporter_name}")
                    self.assertGreater(res.package_size_bytes, 1024)

                    if exporter_name == "zepp-zpk":
                        with zipfile.ZipFile(res.package_path) as zpk:
                            self.assertIn("device.zip", zpk.namelist())
                            self.assertIn("manifest.json", zpk.namelist())
                        with zipfile.ZipFile(res.project_dir / "device.zip") as dzip:
                            app_cfg = json.loads(dzip.read("app.json").decode("utf-8"))
                            self.assertEqual(app_cfg["app"]["appType"], "watchface")
                            self.assertIn("watchface/index.js", dzip.namelist())
                    elif exporter_name == "huawei-hwt":
                        with zipfile.ZipFile(res.package_path) as hwt:
                            names = hwt.namelist()
                            self.assertIn("description.xml", names)
                            self.assertIn("preview/cover.jpg", names)
                            self.assertIn("com.huawei.watchface", names)
                            desc_root = ET.fromstring(hwt.read("description.xml"))
                            self.assertEqual(desc_root.tag, "HwTheme")
                            with zipfile.ZipFile(res.project_dir / "com.huawei.watchface") as inner:
                                in_names = inner.namelist()
                                self.assertIn("watch_face_info.xml", in_names)
                                self.assertIn("watch_face_config.xml", in_names)
                                cfg_root = ET.fromstring(inner.read("watch_face_config.xml"))
                                self.assertEqual(cfg_root.tag, "WatchFaceConfig")
                    elif exporter_name == "easyface-fprj":
                        fprj_files = list(res.project_dir.glob("*.fprj"))
                        self.assertEqual(len(fprj_files), 1)
                        root = ET.parse(fprj_files[0]).getroot()
                        self.assertEqual(root.attrib["DeviceType"], "365")
                    elif exporter_name == "wear-os-wff":
                        wf_xml = res.project_dir / "app" / "src" / "main" / "res" / "raw" / "watchface.xml"
                        self.assertTrue(wf_xml.is_file())
                        root = ET.parse(wf_xml).getroot()
                        self.assertEqual(root.tag, "WatchFace")
                    elif exporter_name == "watchmaker":
                        with zipfile.ZipFile(res.package_path) as wzf:
                            names = wzf.namelist()
                            self.assertIn("watch.xml", names)
                            self.assertIn("watch.meta", names)
                            self.assertIn("preview.jpg", names)
                            wroot = ET.fromstring(wzf.read("watch.xml"))
                            self.assertEqual(wroot.tag, "Watch")
                            self.assertGreater(len(list(wroot)), 1)
                    elif exporter_name == "clockology":
                        with zipfile.ZipFile(res.package_path) as czf:
                            self.assertIn("watch.plist", czf.namelist())
                            pl = plistlib.loads(czf.read("watch.plist"))
                            self.assertEqual(pl["deviceType"], "AppleWatch")
                            self.assertGreater(len(pl["layers"]), 2)
                    elif exporter_name == "garmin-ciq":
                        self.assertTrue((res.project_dir / "manifest.xml").is_file())
                        self.assertTrue((res.project_dir / "source" / "KlokFaceView.mc").is_file())
                    elif exporter_name == "pebble-pbw":
                        with zipfile.ZipFile(res.package_path) as pzf:
                            names = pzf.namelist()
                            self.assertIn("package.json", names)
                            self.assertIn("wscript", names)
                            self.assertIn("src/c/main.c", names)
                            self.assertIn("resources/images/dial.png", names)
                            pkg = json.loads(pzf.read("package.json").decode("utf-8"))
                            self.assertTrue(pkg["pebble"]["watchapp"]["watchface"])
                    elif exporter_name == "banglejs":
                        info_files = list(res.project_dir.glob("*.info"))
                        self.assertEqual(len(info_files), 1)
                    elif exporter_name == "asteroidos":
                        with zipfile.ZipFile(res.package_path) as azf:
                            names = azf.namelist()
                            self.assertTrue(any(n.endswith(".qml") for n in names))
                            self.assertIn("install_adb.sh", names)
                    elif exporter_name == "web-standalone":
                        html_txt = res.package_path.read_text(encoding="utf-8")
                        self.assertIn("<canvas", html_txt)
                        self.assertIn("data:image/png;base64,", html_txt)

    def test_miwtool_bin_direct_ir_compilation(self):
        devs = {d.id: d for d in load_device_registry()}
        rw2l = devs["xiaomi-redmi-watch-2-lite"]
        import klokfaces.adapters  # noqa: F401
        from klokfaces.core.layout import PROCEDURAL_ADAPTERS

        proc_ir = PROCEDURAL_ADAPTERS["bauhaus_white"](rw2l, lang="en", aod=False)
        proc_ir.source_path = None  # force direct miwtool compilation (no fast-path copy!)
        with tempfile.TemporaryDirectory() as td:
            res = export_miwtool_bin(proc_ir, None, rw2l, Path(td))
            self.assertTrue(res.package_path.is_file())
            self.assertGreater(res.package_size_bytes, 10_000)
            decoded = decode_miwtool_bin(res.package_path, slug="bauhaus_white", title="Bauhaus White", lang="en")
            self.assertGreaterEqual(len(decoded.layers), 3)

    def test_dynamic_hourly_and_daily_color_shifting_faces(self):
        from klokfaces.core.ir import DataSource, ImageListLayer
        from klokfaces.core.layout import render_ir_mockup

        devs = {d.id: d for d in load_device_registry()}
        round_dev = devs["amazfit-round-466"]
        rect_dev = devs["xiaomi-redmi-watch-5"]
        pill_dev = devs["xiaomi-band-8-9"]

        # 1. Hourly Bauhaus & Drum Dark/Light shift colors every hour + <12% OPR AOD
        for slug in ("bauhaus_hourly_dark", "bauhaus_hourly_light", "drum_hourly_dark", "drum_hourly_light"):
            src = load_face_ir(slug, lang="en")
            for dev in (round_dev, rect_dev, pill_dev):
                act = adapt_face_to_target(src, dev, aod=False)
                list_layers = [l for l in act.layers if isinstance(l, ImageListLayer) and l.source == DataSource.HOUR]
                self.assertEqual(len(list_layers), 1)
                self.assertEqual(len(list_layers[0].frames), 12)

                m0 = np.asarray(render_ir_mockup(act, dev, {DataSource.HOUR: 0, DataSource.MINUTE: 8, DataSource.SECOND: 13}))[:, :, :3].astype(np.float32)
                m2 = np.asarray(render_ir_mockup(act, dev, {DataSource.HOUR: 2, DataSource.MINUTE: 8, DataSource.SECOND: 13}))[:, :, :3].astype(np.float32)
                m10 = np.asarray(render_ir_mockup(act, dev, {DataSource.HOUR: 10, DataSource.MINUTE: 8, DataSource.SECOND: 13}))[:, :, :3].astype(np.float32)
                self.assertGreater(float(np.abs(m0 - m2).mean()), 0.5)
                self.assertGreater(float(np.abs(m2 - m10).mean()), 0.5)

                aod = adapt_face_to_target(src, dev, aod=True)
                arr = np.asarray(aod.mockup_image)[:, :, :3].astype(np.float32) / 255.0
                self.assertLess(float(arr.mean()) * 100.0, 12.0, f"AOD OPR too high for {slug} -> {dev.id}")

        # 2. Daily Monochrome Calendar shifts color every day (EN & TR) with strict single-color purity
        for lg in ("en", "tr"):
            src = load_face_ir("calendar_daily", lang=lg)
            for dev in (round_dev, rect_dev, pill_dev):
                act = adapt_face_to_target(src, dev, aod=False)
                list_layers = [l for l in act.layers if isinstance(l, ImageListLayer)]
                self.assertEqual(len(list_layers), 1)
                self.assertEqual(list_layers[0].source, DataSource.DAY)
                self.assertGreaterEqual(len(list_layers[0].frames), 28)

                d15 = np.asarray(render_ir_mockup(act, dev, {DataSource.DAY: 15, DataSource.HOUR: 10, DataSource.MINUTE: 9}))[:, :, :3]
                d16 = np.asarray(render_ir_mockup(act, dev, {DataSource.DAY: 16, DataSource.HOUR: 10, DataSource.MINUTE: 9}))[:, :, :3]
                d18 = np.asarray(render_ir_mockup(act, dev, {DataSource.DAY: 18, DataSource.HOUR: 10, DataSource.MINUTE: 9}))[:, :, :3]
                d19 = np.asarray(render_ir_mockup(act, dev, {DataSource.DAY: 19, DataSource.HOUR: 10, DataSource.MINUTE: 9}))[:, :, :3]
                self.assertGreater(float(np.abs(d15.astype(float) - d16.astype(float)).mean()), 0.5)
                self.assertGreater(float(np.abs(d16.astype(float) - d18.astype(float)).mean()), 0.5)
                self.assertGreater(float(np.abs(d18.astype(float) - d19.astype(float)).mean()), 0.5)

                # Day 15 is strictly monochrome red (#DF0E0F): every lit pixel must keep R dominating G & B!
                lit = d15.max(axis=2) > 40
                self.assertTrue(lit.any())
                self.assertGreater(float((d15[lit, 0].astype(float) > d15[lit, 1].astype(float) * 2.5).mean()), 0.99)
                self.assertGreater(float((d15[lit, 0].astype(float) > d15[lit, 2].astype(float) * 2.5).mean()), 0.99)

                aod = adapt_face_to_target(src, dev, aod=True)
                arr = np.asarray(aod.mockup_image)[:, :, :3].astype(np.float32) / 255.0
                self.assertLess(float(arr.mean()) * 100.0, 10.0, f"AOD OPR too high for calendar_daily ({lg}) -> {dev.id}")

        # 3. Verify live dynamic ImageListLayer output across all 12 exporters
        targets_by_exporter = {
            "miwtool-bin": "xiaomi-redmi-watch-2-lite",
            "zepp-zpk": "amazfit-round-466",
            "huawei-hwt": "huawei-round-466",
            "easyface-fprj": "xiaomi-redmi-watch-4",
            "wear-os-wff": "wear-os-wff-450",
            "watchmaker": "watchmaker-round-512",
            "clockology": "apple-watch-clockology-416x496",
            "garmin-ciq": "garmin-ciq-454",
            "pebble-pbw": "pebble-time-144x168",
            "banglejs": "banglejs-2",
            "asteroidos": "asteroidos-round-400",
            "web-standalone": "web-round-480",
        }
        with tempfile.TemporaryDirectory() as td:
            dist = Path(td)
            for face_slug, lg, exp_frames in (
                ("bauhaus_hourly_dark", "en", 12),
                ("bauhaus_hourly_light", "en", 12),
                ("calendar_daily", "tr", 31),
            ):
                for exporter_name, tid in targets_by_exporter.items():
                    res = export_face_for_target(face_slug, devs[tid], lang=lg, dist_root=dist)
                    self.assertTrue(res.package_path.is_file(), f"Missing {face_slug} -> {exporter_name}")
                    if exporter_name == "web-standalone":
                        txt = res.package_path.read_text(encoding="utf-8")
                        self.assertIn('"lists":[{', txt)
                        marker = "const DATA = "
                        s0 = txt.index(marker) + len(marker)
                        s1 = txt.index(";\nconst cv =", s0)
                        payload = json.loads(txt[s0:s1])
                        self.assertGreaterEqual(len(payload["active"]["lists"][0]["frames"]), min(exp_frames, 28))
                    elif exporter_name == "zepp-zpk":
                        with zipfile.ZipFile(res.project_dir / "device.zip") as dz:
                            idx_js = dz.read("watchface/index.js").decode("utf-8")
                            self.assertIn("hmSensor.id.TIME", idx_js)
                            self.assertIn("setProperty(hmUI.prop.SRC", idx_js)
                    elif exporter_name == "wear-os-wff":
                        wf_xml = (res.project_dir / "app" / "src" / "main" / "res" / "raw" / "watchface.xml").read_text(encoding="utf-8")
                        self.assertIn("<Condition>", wf_xml)
                        self.assertIn("[HOUR_0_11]" if "hourly" in face_slug else "[DAY]", wf_xml)
                    elif exporter_name == "huawei-hwt":
                        with zipfile.ZipFile(res.project_dir / "com.huawei.watchface") as inner:
                            cfg = inner.read("watch_face_config.xml").decode("utf-8")
                            self.assertIn("data_hour" if "hourly" in face_slug else "data_day", cfg)
                    elif exporter_name == "easyface-fprj":
                        fp_txt = list(res.project_dir.glob("*.fprj"))[0].read_text(encoding="utf-8")
                        self.assertIn('Index_Src="0811"' if "hourly" in face_slug else 'Index_Src="1812"', fp_txt)
                    elif exporter_name == "watchmaker":
                        with zipfile.ZipFile(res.package_path) as wzf:
                            wxml = wzf.read("watch.xml").decode("utf-8")
                            wroot = ET.fromstring(wxml)
                            opacities = [el.attrib.get("opacity", "") for el in wroot]
                            token = "{dh} %" if "hourly" in face_slug else "{dd} >="
                            self.assertTrue(any(token in op for op in opacities), f"Missing {token!r} in watch.xml")
                    elif exporter_name == "clockology":
                        with zipfile.ZipFile(res.package_path) as czf:
                            pl = plistlib.loads(czf.read("watch.plist"))
                            self.assertTrue(any(l.get("dynamicSource") in ("hour", "day") for l in pl["layers"]))
                    elif exporter_name == "asteroidos":
                        qml_txt = list(res.project_dir.rglob("*.qml"))[0].read_text(encoding="utf-8")
                        self.assertIn("getHours() % 12" if "hourly" in face_slug else "getDate()", qml_txt)
                    elif exporter_name == "garmin-ciq":
                        mc_txt = (res.project_dir / "source" / "KlokFaceView.mc").read_text(encoding="utf-8")
                        self.assertIn("_listIds", mc_txt)
                    elif exporter_name == "banglejs":
                        self.assertTrue(list(res.project_dir.glob("*.f0.img")))
                    elif exporter_name == "pebble-pbw":
                        with zipfile.ZipFile(res.package_path) as pzf:
                            pkg = json.loads(pzf.read("package.json").decode("utf-8"))
                            self.assertTrue(any(m["name"] == "IMAGE_DIAL_0" for m in pkg["pebble"]["resources"]["media"]))

    def test_animated_user_faces_across_ecosystems(self):
        from klokfaces.core.ir import DataSource, ImageListLayer, RotationalMaskLayer
        from klokfaces.core.layout import render_ir_mockup

        devs = {d.id: d for d in load_device_registry()}
        shape_targets = ("amazfit-round-466", "xiaomi-redmi-watch-5", "xiaomi-band-8-9")

        # 1. Verify live multi-frame animations & low-OPR OLED AOD across ONLY the 7 animated user faces
        for slug, lg, expected_name, expected_frames, s_a, s_b, min_diff in (
            ("silk_ribbon", "tr", "silk_wave", 8, 0, 3, 1.5),
            ("octopus", "tr", "octopus_anim", 8, 0, 2, 0.5),
            ("cozy_plush", "tr", "cozy_plush_anim", 8, 0, 2, 0.4),
            ("memoji", "tr", "memoji_anim", 8, 0, 2, 0.4),
            ("terracotta", "tr", "terracotta_anim", 8, 0, 2, 0.15),
            ("sunny_prism", "tr", "sunny_prism_anim", 8, 0, 2, 0.2),
            ("orb_bot", "tr", "orb_bot_anim", 8, 0, 2, 0.15),
        ):
            src = load_face_ir(slug, lang=lg)
            for tid in shape_targets:
                dev = devs[tid]
                act = adapt_face_to_target(src, dev, aod=False)
                anim = [l for l in act.layers if isinstance(l, ImageListLayer) and l.name == expected_name]
                self.assertEqual(len(anim), 1, f"Missing {expected_name} on {slug} -> {tid}")
                self.assertEqual(anim[0].source, DataSource.SECOND)
                self.assertEqual(len(anim[0].frames), expected_frames)

                fa = np.asarray(render_ir_mockup(act, dev, {DataSource.HOUR: 10, DataSource.MINUTE: 9, DataSource.SECOND: s_a}))[:, :, :3].astype(np.float32)
                fb = np.asarray(render_ir_mockup(act, dev, {DataSource.HOUR: 10, DataSource.MINUTE: 9, DataSource.SECOND: s_b}))[:, :, :3].astype(np.float32)
                self.assertGreater(float(np.abs(fa - fb).mean()), min_diff, f"Static frames on {slug} -> {tid}")

                aod = adapt_face_to_target(src, dev, aod=True)
                self.assertFalse(any(isinstance(l, ImageListLayer) and l.source == DataSource.SECOND for l in aod.layers))
                arr = np.asarray(aod.mockup_image)[:, :, :3].astype(np.float32) / 255.0
                self.assertLess(float(arr.mean()) * 100.0, 16.0, f"OLED AOD OPR too high on {slug} -> {tid}")

        # 1b. Verify the 6 reverted static-graphic faces have ZERO SECOND sprite animations
        for slug, lg in (
            ("diver_light", "en"),
            ("diver_indigo", "en"),
            ("drum_gold", "en"),
            ("drum_crimson", "en"),
            ("retro_film", "tr"),
            ("polka_arms", "en"),
        ):
            src = load_face_ir(slug, lang=lg)
            for tid in shape_targets:
                act = adapt_face_to_target(src, devs[tid], aod=False)
                self.assertFalse(
                    any(isinstance(l, ImageListLayer) and l.source == DataSource.SECOND for l in act.layers),
                    f"Unexpected SECOND animation left on reverted static face {slug} -> {tid}",
                )

        # 2. azure_sweep uses RotationalMaskLayer(SECOND) & ultratr uses RotationalMaskLayer(MINUTE)
        for sw_slug, expected_src in (("azure_sweep", DataSource.SECOND), ("ultratr", DataSource.MINUTE)):
            sw_src = load_face_ir(sw_slug, lang="en")
            sw_act = adapt_face_to_target(sw_src, devs["amazfit-round-466"], aod=False)
            self.assertTrue(
                any(isinstance(l, RotationalMaskLayer) and l.source == expected_src for l in sw_act.layers),
                f"Expected RotationalMaskLayer({expected_src}) on {sw_slug}",
            )

        # 3. Verify animations ONLY on the 8 smooth rich-graphics ecosystems; 4 low-power ecosystems stay static
        targets_by_exporter = {
            "miwtool-bin": "xiaomi-redmi-watch-2-lite",
            "zepp-zpk": "amazfit-round-466",
            "huawei-hwt": "huawei-round-466",
            "easyface-fprj": "xiaomi-redmi-watch-4",
            "wear-os-wff": "wear-os-wff-450",
            "watchmaker": "watchmaker-round-512",
            "clockology": "apple-watch-clockology-416x496",
            "garmin-ciq": "garmin-ciq-454",
            "pebble-pbw": "pebble-time-144x168",
            "banglejs": "banglejs-2",
            "asteroidos": "asteroidos-round-400",
            "web-standalone": "web-round-480",
        }
        with tempfile.TemporaryDirectory() as td:
            dist = Path(td)
            for face_slug, lg in (("silk_ribbon", "tr"), ("octopus", "tr")):
                for exp_name, tid in targets_by_exporter.items():
                    res = export_face_for_target(face_slug, devs[tid], lang=lg, dist_root=dist)
                    self.assertTrue(res.package_path.is_file(), f"Missing {face_slug} -> {exp_name}")
                    if exp_name == "web-standalone":
                        txt = res.package_path.read_text(encoding="utf-8")
                        self.assertIn('"lists":[{', txt)
                    elif exp_name == "zepp-zpk":
                        with zipfile.ZipFile(res.project_dir / "device.zip") as dz:
                            self.assertIn("IMG_ANIM", dz.read("watchface/index.js").decode("utf-8"))
                    elif exp_name == "wear-os-wff":
                        wf_xml = (res.project_dir / "app" / "src" / "main" / "res" / "raw" / "watchface.xml").read_text(encoding="utf-8")
                        self.assertIn("[SECOND_MILLISECOND]", wf_xml)
                    elif exp_name == "asteroidos":
                        qml = list(res.project_dir.rglob("*.qml"))[0].read_text(encoding="utf-8")
                        self.assertIn("Timer {", qml)
                        self.assertIn("animTick", qml)
                    elif exp_name == "watchmaker":
                        with zipfile.ZipFile(res.package_path) as wzf:
                            self.assertIn("{dss}", wzf.read("watch.xml").decode("utf-8"))
                    elif exp_name == "huawei-hwt":
                        with zipfile.ZipFile(res.project_dir / "com.huawei.watchface") as inner:
                            self.assertIn('type="ANIMATION"', inner.read("watch_face_config.xml").decode("utf-8"))
                    elif exp_name == "easyface-fprj":
                        fp_txt = list(res.project_dir.glob("*.fprj"))[0].read_text(encoding="utf-8")
                        self.assertIn('Index_Src="1811"', fp_txt)
                    elif exp_name == "clockology":
                        with zipfile.ZipFile(res.package_path) as czf:
                            pl = plistlib.loads(czf.read("watch.plist"))
                            self.assertTrue(any(l.get("fps") == 12 for l in pl["layers"]))
                    elif exp_name == "garmin-ciq":
                        mc_txt = (res.project_dir / "source" / "KlokFaceView.mc").read_text(encoding="utf-8")
                        self.assertNotIn("clockTime.sec %", mc_txt)
                        self.assertEqual(list((res.project_dir / "resources" / "drawables").glob("list_*_f0.png")), [])
                    elif exp_name == "banglejs":
                        self.assertEqual(list(res.project_dir.glob("*.s0.img")), [])
                        app_js = list(res.project_dir.glob("*.app.js"))[0].read_text(encoding="utf-8")
                        self.assertNotIn("getSeconds() %", app_js)
                    elif exp_name == "pebble-pbw":
                        c_txt = (res.project_dir / "src" / "c" / "main.c").read_text(encoding="utf-8")
                        self.assertNotIn("SECOND_UNIT", c_txt)
                        with zipfile.ZipFile(res.package_path) as pzf:
                            pkg = json.loads(pzf.read("package.json").decode("utf-8"))
                            self.assertFalse(any(m["name"] == "IMAGE_DIAL_0" for m in pkg["pebble"]["resources"]["media"]))
                    elif exp_name == "miwtool-bin":
                        expected_bin = FACES_DIR / face_slug / (f"{face_slug}.bin" if lg == "en" else f"{face_slug}_tr.bin")
                        self.assertEqual(res.package_size_bytes, expected_bin.stat().st_size)
            # Check diver_light keeps crisp <Sweep> second hand on Wear OS without crest_glint
            dl_wff = export_face_for_target("diver_light", devs["wear-os-wff-450"], lang="en", dist_root=dist)
            wf_xml = (dl_wff.project_dir / "app" / "src" / "main" / "res" / "raw" / "watchface.xml").read_text(encoding="utf-8")
            self.assertIn("<Sweep", wf_xml)
            self.assertNotIn("[SECOND_MILLISECOND]", wf_xml)
            # Check azure_sweep emits live 60fps sweep in web-standalone
            az_web = export_face_for_target("azure_sweep", devs["web-round-480"], lang="en", dist_root=dist)
            self.assertIn('"sweeps":[{', az_web.package_path.read_text(encoding="utf-8"))

    def test_web_hub_comparison_sheet_doctor_and_zepp_qr(self):
        self.assertEqual(cli_main(["doctor"]), 0)
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            export_face_for_target("minimal_60", load_device_registry()[1], lang="en", dist_root=tmp / "dist")
            idx = build_static_site(tmp / "site", dist_packages_dir=tmp / "dist" / "packages", copy_packages=True)
            self.assertTrue(idx.is_file())
            cat = json.loads((tmp / "site" / "catalog.json").read_text(encoding="utf-8"))
            self.assertEqual(cat["total_faces"], 95)
            self.assertEqual(cat["total_targets"], 50)
            self.assertEqual(cat["total_ecosystems"], 12)
            self.assertIn("amazfit-round-480:minimal_60_en", cat["packages"])

            sheet = generate_comparison_sheet(
                "bauhaus_white", lang="en", out_path=tmp / "sheet.png", target_ids=ALL_ECOSYSTEM_TARGETS, max_cols=4
            )
            self.assertTrue(sheet.is_file())

            qr_txt = render_qr_ascii_and_png("http://192.168.1.10:8765/minimal_60.zpk", tmp / "qr.png")
            self.assertTrue((tmp / "qr.png").is_file())
            self.assertGreater(len(qr_txt), 20)

    def test_custom_locale_and_interactive_wizard(self):
        from klokfaces.core.ir import DataSource
        from klokfaces.core.layout import render_ir_mockup
        from klokfaces.core.locales import LocaleCustomization, mon_to_sun_to_fw_dow, use_locale_override
        from klokfaces.wizard import run_interactive_creator

        devs = {d.id: d for d in load_device_registry()}
        rw2l = devs["xiaomi-redmi-watch-2-lite"]
        rect5 = devs["xiaomi-redmi-watch-5"]
        rnd = devs["amazfit-round-466"]
        web = devs["web-round-480"]

        # 1. German (`de`) and Custom Drum (`KLOK`, custom Mon..Sun weekdays, year 2027)
        en_src = load_face_ir("drum_crimson", lang="en")
        en_img = np.asarray(adapt_face_to_target(en_src, rect5, aod=False).mockup_image)[:, :, :3].astype(np.float32)

        de_loc = LocaleCustomization(code="de")
        with use_locale_override(de_loc):
            de_ir = adapt_face_to_target(en_src, rect5, aod=False)
        de_img = np.asarray(de_ir.mockup_image)[:, :, :3].astype(np.float32)
        self.assertGreater(float(np.abs(en_img - de_img).mean()), 1.0)

        custom_drum = LocaleCustomization(
            code="custom",
            drum_header="KLOK",
            drum_weekdays=mon_to_sun_to_fw_dow(["MON1", "TUE2", "WED3", "THU4", "FRI5", "SAT6", "SUN7"]),
            year=2027,
        )
        with tempfile.TemporaryDirectory() as td:
            dist = Path(td)
            # RW2L direct compile must bypass prebuilt fast-path and produce valid zero-fallback .bin
            res_bin = export_face_for_target("drum_crimson", rw2l, lang="en", dist_root=dist, custom_locale=custom_drum)
            self.assertTrue(res_bin.package_path.name.endswith("_custom.bin"))
            self.assertIn("Compiled directly", " ".join(res_bin.notes))
            dec = decode_miwtool_bin(res_bin.package_path, slug="drum_crimson", lang="custom")
            self.assertEqual([l.name for l in dec.layers if l.name.startswith("fallback_")], [])

            res_zpk = export_face_for_target("drum_crimson", rnd, lang="en", dist_root=dist, custom_locale=de_loc)
            self.assertTrue(res_zpk.package_path.is_file())

            res_html = export_face_for_target("drum_crimson", web, lang="en", dist_root=dist, custom_locale=custom_drum)
            self.assertIn("<canvas", res_html.package_path.read_text(encoding="utf-8"))

            # 2. French (`fr`) and Custom month/weekdays/year for calendar_cyan & calendar_daily
            fr_loc = LocaleCustomization(code="fr", month=12)
            cal_custom = LocaleCustomization(
                code="custom",
                month=1,
                calendar_month_override="JANVIER",
                calendar_weekdays=("Lu", "Ma", "Me", "Je", "Ve", "Sa", "Di"),
                year=2028,
            )
            for slug in ("calendar_cyan", "calendar_daily"):
                src = load_face_ir(slug, lang="en")
                base_px = np.asarray(render_ir_mockup(adapt_face_to_target(src, rect5, aod=False), rect5, {DataSource.DAY: 10}))[:, :, :3].astype(np.float32)
                with use_locale_override(fr_loc):
                    fr_px = np.asarray(render_ir_mockup(adapt_face_to_target(src, rect5, aod=False), rect5, {DataSource.DAY: 10}))[:, :, :3].astype(np.float32)
                self.assertGreater(float(np.abs(base_px - fr_px).mean()), 0.25)

                rc = export_face_for_target(slug, rnd, lang="en", dist_root=dist, custom_locale=cal_custom)
                self.assertTrue(rc.package_path.is_file())
                self.assertTrue(rc.mockup_path.is_file())

            # 3. Scripted interactive terminal creator run (search 'balance', search 'drum_crimson', German, customize -> ZEIT, exit)
            answers = iter(["balance", "drum_crimson", "3", "y", "KLOX", "", "2027", "n"])
            logs: list[str] = []
            rc_wiz = run_interactive_creator(
                out_dir=dist / "wizard_out",
                input_fn=lambda _prompt: next(answers),
                output_fn=logs.append,
            )
            self.assertEqual(rc_wiz, 0)
            joined = "\n".join(logs)
            self.assertIn("[OK] Package:", joined)
            self.assertTrue(any((dist / "wizard_out").rglob("*.zpk")))
            self.assertTrue(any((dist / "wizard_out").rglob("mockup.png")))

    def test_non_latin_script_shaping_fonts_and_rendering(self):
        from PIL import Image, ImageDraw
        from klokfaces.core.ir import DataSource
        from klokfaces.core.layout import render_ir_mockup
        from klokfaces.core.locales import BUILTIN_LOCALES, LocaleCustomization, use_locale_override
        from klokfaces.core.text_shaping import (
            detect_script,
            reorder_rtl_visual,
            resolve_font,
            shape_arabic_presentation_forms,
            shape_text,
        )

        # 1. Script detection
        self.assertEqual(detect_script("TIME"), "latin")
        self.assertEqual(detect_script("ЧАС"), "cyrillic")
        self.assertEqual(detect_script("ΩΡΑ"), "greek")
        self.assertEqual(detect_script("木曜"), "cjk")
        self.assertEqual(detect_script("おはよう"), "kana")
        self.assertEqual(detect_script("시간"), "hangul")
        self.assertEqual(detect_script("الوقت"), "arabic")
        self.assertEqual(detect_script("שבת"), "hebrew")

        # 2. Pure-Python Arabic contextual shaping & Lam-Alef ligatures
        self.assertIn("\uFEF7", shape_arabic_presentation_forms("الأحد"))     # ل + أ -> isolated ligature
        self.assertIn("\uFEF9", shape_arabic_presentation_forms("الإثنين"))   # ل + إ -> isolated ligature
        self.assertIn("\uFEFC", shape_arabic_presentation_forms("الثلاثاء"))  # ث + ل + ا -> final ligature
        shaped_dec = shape_arabic_presentation_forms("ديسمبر")
        self.assertEqual(shaped_dec[0], "\uFEA9")   # د isolated
        self.assertEqual(shaped_dec[-1], "\uFEAE")  # ر final

        # 3. Pure-Python RTL visual reordering (mixed RTL + LTR)
        mixed = reorder_rtl_visual(shape_arabic_presentation_forms("ديسمبر 2026"))
        self.assertTrue(mixed.startswith("2026 "))
        self.assertTrue(mixed.endswith("\uFEA9"))  # د on the visual right
        self.assertTrue(len(shape_text("الوقت")) >= 4)

        # 4. Zero `.notdef` tofu glyphs across all 15 built-in locales
        def _glyph_bytes(font, ch):
            im = Image.new("L", (44, 44), 0)
            ImageDraw.Draw(im).text((6, 6), ch, font=font, fill=255)
            return im.tobytes()

        for code, preset in BUILTIN_LOCALES.items():
            samples = [preset.drum_header, *preset.drum_weekdays, *preset.calendar_months, *preset.calendar_weekdays]
            for word in samples:
                disp = shape_text(word)
                for style in ("rounded", "block"):
                    f = resolve_font(disp, 32, style=style, weight=780, locale_code=code)
                    notdef = _glyph_bytes(f, "\uFFFF")
                    for ch in set(disp):
                        if ord(ch) < 128 or ch.isspace():
                            continue
                        self.assertNotEqual(
                            _glyph_bytes(f, ch),
                            notdef,
                            f"Missing glyph U+{ord(ch):04X} ({ch!r}) for locale={code!r} word={word!r} style={style!r}",
                        )

        # 5. Render Drum, Monochrome Calendar, and Daily Calendar across all 6 new non-Latin presets
        devs = {d.id: d for d in load_device_registry()}
        rw2l = devs["xiaomi-redmi-watch-2-lite"]
        rect5 = devs["xiaomi-redmi-watch-5"]
        rnd = devs["amazfit-round-466"]
        drum_src = load_face_ir("drum_crimson", lang="en")
        cal_src = load_face_ir("calendar_cyan", lang="en")
        daily_src = load_face_ir("calendar_daily", lang="en")

        for code in ("ru", "el", "ja", "ko", "zh", "ar"):
            loc = LocaleCustomization(code=code, month=12, year=2026)
            with use_locale_override(loc):
                for target in (rect5, rnd):
                    d_im = adapt_face_to_target(drum_src, target, aod=False).mockup_image
                    self.assertEqual(d_im.size, (target.width, target.height))
                    d_arr = np.asarray(d_im)[:, :, :3]
                    # Weekday row (bottom band) must have bright ink pixels
                    self.assertGreater(int(d_arr[int(target.height * 0.66):int(target.height * 0.87)].max()), 120)

                    c_im = render_ir_mockup(adapt_face_to_target(cal_src, target, aod=False), target, {DataSource.DAY: 18})
                    self.assertEqual(c_im.size, (target.width, target.height))
                    c_arr = np.asarray(c_im)[:, :, :3]
                    self.assertGreater(int(c_arr[:int(target.height * 0.25)].max()), 120)

                    dy_im = render_ir_mockup(adapt_face_to_target(daily_src, target, aod=False), target, {DataSource.DAY: 18})
                    self.assertEqual(dy_im.size, (target.width, target.height))

        # 6. Direct RW2L .bin compilation for Japanese & Arabic (zero fallback layers)
        with tempfile.TemporaryDirectory() as td:
            dist = Path(td)
            for code in ("ja", "ar"):
                res_bin = export_face_for_target(
                    "drum_crimson",
                    rw2l,
                    lang="en",
                    dist_root=dist,
                    custom_locale=LocaleCustomization(code=code),
                )
                self.assertTrue(res_bin.package_path.name.endswith(f"_{code}.bin"))
                dec = decode_miwtool_bin(res_bin.package_path, slug="drum_crimson", lang=code)
                self.assertEqual([l.name for l in dec.layers if l.name.startswith("fallback_")], [])

    def test_option2_all_56_text_faces_localized_and_non_latin(self):
        from PIL import Image, ImageDraw
        from klokfaces.core.ir import DataSource
        from klokfaces.core.layout import render_ir_mockup
        from klokfaces.core.locales import (
            BUILTIN_LOCALES,
            LocaleCustomization,
            face_text_kind,
            use_locale_override,
        )
        from klokfaces.core.text_shaping import resolve_font, shape_text

        # 1. Exact classification of all 95 faces (30 drum + 15 calendar + 8 weekday + 1 weather + 2 hud = 56)
        counts: dict[str | None, int] = {}
        for entry in CURATED_FACES:
            k = face_text_kind(entry.slug)
            counts[k] = counts.get(k, 0) + 1
        self.assertEqual(counts.get("drum"), 30)
        self.assertEqual(counts.get("calendar"), 15)
        self.assertEqual(counts.get("weekday"), 8)
        self.assertEqual(counts.get("weather"), 1)
        self.assertEqual(counts.get("hud"), 2)
        self.assertEqual(counts.get(None), 39)

        # 2. Zero .notdef tofu glyphs for short_weekdays, short_months, weather_labels, hud_units across all 15 locales
        def _glyph_bytes(font, ch):
            im = Image.new("L", (44, 44), 0)
            ImageDraw.Draw(im).text((6, 6), ch, font=font, fill=255)
            return im.tobytes()

        for code, preset in BUILTIN_LOCALES.items():
            samples = [*preset.short_weekdays, *preset.short_months, *preset.weather_labels, *preset.hud_units]
            for word in samples:
                disp = shape_text(word)
                for style in ("rounded", "block"):
                    f = resolve_font(disp, 32, style=style, weight=760, locale_code=code)
                    notdef = _glyph_bytes(f, "\uFFFF")
                    for ch in set(disp):
                        if ord(ch) < 128 or ch.isspace():
                            continue
                        self.assertNotEqual(
                            _glyph_bytes(f, ch),
                            notdef,
                            f"Missing glyph U+{ord(ch):04X} ({ch!r}) locale={code!r} word={word!r} style={style!r}",
                        )

        # 3. All 11 Option-2 faces respond to non-Latin overrides on both rect & round
        eleven_slugs = [
            "utility", "terracotta", "sunny_prism", "orb_bot", "cozy_plush",
            "actanalog", "retro_film", "silk_ribbon", "ultratr", "memoji", "octopus",
        ]
        override_codes = ["ru", "el", "ja", "ko", "zh", "ar"]
        devs = {d.id: d for d in load_device_registry()}
        rw2l = devs["xiaomi-redmi-watch-2-lite"]
        rect5 = devs["xiaomi-redmi-watch-5"]
        rnd = devs["amazfit-round-466"]
        sample_state = {
            DataSource.HOUR: 10,
            DataSource.MINUTE: 9,
            DataSource.SECOND: 25,
            DataSource.DAY: 18,
            DataSource.MONTH: 12,
            DataSource.WEEKDAY: 4,
            DataSource.WEATHER_TYPE: 1,
        }

        for idx, slug in enumerate(eleven_slugs):
            src = load_face_ir(slug, lang="en")
            code = override_codes[idx % len(override_codes)]
            loc = LocaleCustomization(code=code)
            for target in (rect5, rnd):
                base_im = np.asarray(render_ir_mockup(adapt_face_to_target(src, target, aod=False), target, sample_state))[:, :, :3].astype(np.float32)
                with use_locale_override(loc):
                    loc_im = np.asarray(render_ir_mockup(adapt_face_to_target(src, target, aod=False), target, sample_state))[:, :, :3].astype(np.float32)
                diff = float(np.abs(base_im - loc_im).mean())
                self.assertGreater(diff, 0.05, f"{slug} ({code}) on {target.id} did not change pixels (diff={diff:.4f})")

        # 4. AOD OPR < 16% on procedural HUD faces with Arabic/Japanese override
        for slug, code in (("utility", "ar"), ("ultratr", "ja"), ("silk_ribbon", "ar")):
            src = load_face_ir(slug, lang="en")
            with use_locale_override(LocaleCustomization(code=code)):
                aod_im = adapt_face_to_target(src, rnd, aod=True).mockup_image
            arr = np.asarray(aod_im)[:, :, :3].astype(np.float32) / 255.0
            opr = float(arr.mean()) * 100.0
            self.assertLess(opr, 16.0, f"AOD OPR too high ({opr:.1f}%) on {slug} ({code})")

        # 5. Direct RW2L .bin export for cozy_plush (ja) & silk_ribbon (ar) — zero fallback layers
        with tempfile.TemporaryDirectory() as td:
            dist = Path(td)
            for slug, code in (("cozy_plush", "ja"), ("silk_ribbon", "ar")):
                res = export_face_for_target(
                    slug, rw2l, lang="en", dist_root=dist, custom_locale=LocaleCustomization(code=code)
                )
                self.assertTrue(res.package_path.name.endswith(f"_{code}.bin"))
                dec = decode_miwtool_bin(res.package_path, slug=slug, lang=code)
                self.assertEqual([l.name for l in dec.layers if l.name.startswith("fallback_")], [])


if __name__ == "__main__":
    unittest.main()
