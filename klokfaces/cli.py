"""
Unified Command-Line Interface for Klokfaces (`python3 -m klokfaces`).

Commands:
  (no args)   Launch the interactive terminal watchface creator wizard
  create      Launch the interactive terminal watchface creator wizard
  faces       List all 95 curated watchfaces (categories, EN/TR variants)
  targets     List all 50 store-free target smartwatch profiles (166 models, 12 ecosystems)
  doctor      Verify registry policy, exporter coverage, catalog parity & local toolchains
  build       Compile/package one or all watchfaces (with optional --locale / custom text)
  sheet       Render a multi-device Active + AOD visual comparison sheet
  site        Generate the zero-backend static Web Catalog & Sideload Hub (`site/`)
  serve-zepp  Start local Wi-Fi QR sideload server for Amazfit / Zepp OS `.zpk`
  upload      Upload a `.bin` watchface over BLE to Redmi Watch 2 Lite / POCO Watch
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import subprocess
import sys
import time
from pathlib import Path

from klokfaces.core.catalog import (
    CURATED_FACES,
    FACE_BY_SLUG,
    REPO_ROOT,
    TargetDeviceProfile,
    available_languages_for_face,
    load_device_registry,
)
from klokfaces.core.locales import (
    BUILTIN_LOCALES,
    LOCALE_ORDER,
    LocaleCustomization,
    face_text_kind,
    mon_to_sun_to_fw_dow,
)
from klokfaces.exporters import DEFAULT_DIST_ROOT, export_face_for_target
from klokfaces.sheets import ALL_ECOSYSTEM_TARGETS, DEFAULT_SHOWCASE_TARGETS, generate_comparison_sheet
from klokfaces.web_hub import build_static_site
from klokfaces.wizard import run_interactive_creator
from klokfaces.zepp_qr import serve_zpk_with_qr


def _cmd_faces(_args: argparse.Namespace) -> int:
    print(f"Klokfaces Curated Catalog — {len(CURATED_FACES)} Watchfaces:\n")
    print(f"  {'SLUG':<17} {'TITLE':<18} {'LANGS':<9} {'STRAP':<7} {'CATEGORY'}")
    print("  " + "-" * 74)
    total_bins = 0
    for f in CURATED_FACES:
        langs = available_languages_for_face(f.slug)
        total_bins += len(langs)
        print(f"  {f.slug:<17} {f.title:<18} {','.join(langs):<9} {f.strap:<7} {f.category}")
    print(f"\nTotal: {len(CURATED_FACES)} watchfaces ({total_bins} localized EN/TR binaries).")
    return 0


def _cmd_targets(args: argparse.Namespace) -> int:
    devs = load_device_registry()
    if args.exporter:
        devs = [d for d in devs if d.exporter == args.exporter]
    total_models = sum(len(d.compatible_models) for d in devs)
    print(f"Klokfaces Store-Free Target Matrix — {len(devs)} Profiles ({total_models} Watch/Band Models):\n")
    print(f"  {'TARGET ID':<32} {'SHAPE':<6} {'RES':<9} {'AOD':<5} {'EXT':<11} {'TIER':<15} {'MODEL'}")
    print("  " + "-" * 112)
    for d in devs:
        res = f"{d.width}x{d.height}"
        aod = "yes" if d.aod_supported else "no"
        print(f"  {d.id:<32} {d.shape:<6} {res:<9} {aod:<5} {d.package_ext:<11} {d.delivery_tier:<15} {d.model}")
    return 0


def _export_job(job: tuple[str, TargetDeviceProfile, str, Path, LocaleCustomization | None]) -> dict:
    slug, dev, lang, dist_root, custom_locale = job
    res = export_face_for_target(slug, dev, lang=lang, dist_root=dist_root, custom_locale=custom_locale)
    return {
        "face": res.face_slug,
        "title": res.face_title,
        "lang": res.lang,
        "target": res.target_id,
        "model": res.target_model,
        "exporter": res.exporter,
        "delivery_tier": res.delivery_tier,
        "package": str(res.package_path.relative_to(dist_root)),
        "mockup": str(res.mockup_path.relative_to(dist_root)),
        "aod_mockup": str(res.aod_mockup_path.relative_to(dist_root)) if res.aod_mockup_path else None,
        "size_bytes": res.package_size_bytes,
    }


def _build_custom_locale_from_args(args: argparse.Namespace, slugs: list[str]) -> LocaleCustomization | None:
    has_override = any([
        args.locale,
        args.header,
        args.weekdays,
        args.weather,
        args.month_name,
        args.month is not None,
        args.year is not None,
    ])
    if not has_override:
        return None
    code = (args.locale or (args.lang if args.lang in ("en", "tr") else "en")).lower()
    if code != "custom" and code not in BUILTIN_LOCALES:
        raise SystemExit(f"Unknown locale {code!r}. Choose from: {', '.join(LOCALE_ORDER)}, custom.")

    drum_weekdays: tuple[str, ...] | None = None
    calendar_weekdays: tuple[str, ...] | None = None
    short_weekdays: tuple[str, ...] | None = None
    weather_labels: tuple[str, ...] | None = None
    if args.weekdays:
        parts = [p.strip() for p in args.weekdays.split(",") if p.strip()]
        if len(parts) != 7:
            raise SystemExit(f"--weekdays must provide 7 comma-separated labels (Mon..Sun), got {len(parts)}.")
        kinds = {face_text_kind(s) for s in slugs}
        if "drum" in kinds:
            drum_weekdays = mon_to_sun_to_fw_dow(parts)
        if "calendar" in kinds:
            calendar_weekdays = tuple(parts)
        if kinds & {"weekday", "hud"}:
            short_weekdays = mon_to_sun_to_fw_dow(parts)
    if args.weather:
        wparts = [p.strip() for p in args.weather.split(",") if p.strip()]
        if len(wparts) != 7:
            raise SystemExit(f"--weather must provide 7 comma-separated labels (Clear..Foggy), got {len(wparts)}.")
        weather_labels = tuple(wparts)

    return LocaleCustomization(
        code=code,
        drum_header=args.header,
        drum_weekdays=drum_weekdays,
        calendar_month_override=args.month_name,
        calendar_weekdays=calendar_weekdays,
        short_weekdays=short_weekdays,
        weather_labels=weather_labels,
        month=args.month,
        year=args.year,
    )


def _cmd_build(args: argparse.Namespace) -> int:
    devs = load_device_registry()
    dev_map = {d.id: d for d in devs}

    if args.face == "all":
        slugs = [f.slug for f in CURATED_FACES]
    else:
        slugs = [s.strip() for s in args.face.split(",") if s.strip()]
        for s in slugs:
            if s not in FACE_BY_SLUG:
                raise SystemExit(f"Unknown face {s!r}. Run `python3 -m klokfaces faces`.")

    if args.target == "all":
        targets = devs
    elif args.target == "direct":
        targets = [d for d in devs if d.delivery_tier == "direct-binary"]
    elif args.target == "project":
        targets = [d for d in devs if d.delivery_tier == "project-bundle"]
    elif args.target == "ecosystems":
        targets = [dev_map[tid] for tid in ALL_ECOSYSTEM_TARGETS if tid in dev_map]
    elif args.target.startswith("exporter:"):
        exp_name = args.target.split(":", 1)[1].strip()
        targets = [d for d in devs if d.exporter == exp_name]
        if not targets:
            raise SystemExit(f"No targets match exporter {exp_name!r}. Run `python3 -m klokfaces targets`.")
    else:
        tids = [t.strip() for t in args.target.split(",") if t.strip()]
        targets = []
        for tid in tids:
            if tid not in dev_map:
                raise SystemExit(f"Unknown target {tid!r}. Run `python3 -m klokfaces targets`.")
            targets.append(dev_map[tid])

    dist_root = Path(args.out).resolve()
    dist_root.mkdir(parents=True, exist_ok=True)

    custom_locale = _build_custom_locale_from_args(args, slugs)
    jobs: list[tuple[str, TargetDeviceProfile, str, Path, LocaleCustomization | None]] = []
    for slug in slugs:
        if custom_locale is not None:
            eff_lang = custom_locale.code if custom_locale.code in ("en", "tr") else "en"
            chosen_langs = [eff_lang]
        else:
            avail_langs = available_languages_for_face(slug)
            if args.lang == "all":
                chosen_langs = avail_langs
            elif args.lang == "tr":
                chosen_langs = ["tr"] if "tr" in avail_langs else ["en"]
            else:
                chosen_langs = ["en"]
        for lg in chosen_langs:
            for dev in targets:
                jobs.append((slug, dev, lg, dist_root, custom_locale))

    t0 = time.perf_counter()
    print(f"Building {len(jobs)} store-free watchface package(s) into {dist_root} ...")

    records: list[dict] = []
    if args.workers > 1 and len(jobs) > 2:
        with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as pool:
            for rec in pool.map(_export_job, jobs):
                records.append(rec)
                if not args.quiet:
                    print(
                        f"  [OK] {rec['face']:<16} ({rec['lang']}) -> {rec['target']:<31} "
                        f"{rec['size_bytes'] // 1024:>4} KB  {Path(rec['package']).name}"
                    )
    else:
        for job in jobs:
            rec = _export_job(job)
            records.append(rec)
            if not args.quiet:
                print(
                    f"  [OK] {rec['face']:<16} ({rec['lang']}) -> {rec['target']:<31} "
                    f"{rec['size_bytes'] // 1024:>4} KB  {Path(rec['package']).name}"
                )

    dt = time.perf_counter() - t0
    total_kb = sum(r["size_bytes"] for r in records) // 1024
    manifest_path = dist_root / "manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "generated_count": len(records),
                "total_size_kb": total_kb,
                "elapsed_seconds": round(dt, 2),
                "packages": records,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"\nCompleted {len(records)} package(s) ({total_kb} KB) in {dt:.2f}s -> {manifest_path}")
    return 0


def _cmd_sheet(args: argparse.Namespace) -> int:
    out = Path(args.out).resolve() if args.out else None
    tids = ALL_ECOSYSTEM_TARGETS if args.all_ecosystems else DEFAULT_SHOWCASE_TARGETS
    cols = 4 if args.all_ecosystems else 5
    sheet_path = generate_comparison_sheet(args.face, lang=args.lang, out_path=out, target_ids=tids, max_cols=cols)
    print(f"Generated multi-device comparison sheet -> {sheet_path}")
    return 0


def _cmd_site(args: argparse.Namespace) -> int:
    out_dir = Path(args.out).resolve()
    dist_pkg_dir = Path(args.dist).resolve() / "packages"
    idx = build_static_site(out_dir, dist_packages_dir=dist_pkg_dir, copy_packages=args.copy_packages)
    print(f"Built static Store-Free Watchface Hub -> {idx}")
    return 0


def _cmd_serve_zepp(args: argparse.Namespace) -> int:
    serve_zpk_with_qr(Path(args.file).resolve(), host_ip=args.host, port=args.port)
    return 0


def _cmd_upload(args: argparse.Namespace) -> int:
    uploader = REPO_ROOT / "klokfaces" / "ble" / "watchface_uploader.py"
    cmd = [sys.executable, str(uploader), "upload", "--address", args.address, str(Path(args.file).resolve())]
    if args.auth_key:
        cmd.extend(["--auth-key", args.auth_key])
    return subprocess.call(cmd)


def _cmd_doctor(_args: argparse.Namespace) -> int:
    import shutil
    from klokfaces.core.catalog import FACES_DIR
    from klokfaces.exporters.base import EXPORTERS

    errors: list[str] = []
    devs = load_device_registry()
    reg_exporters = sorted({d.exporter for d in devs})
    total_models = sum(len(d.compatible_models) for d in devs)

    print("Klokfaces Infrastructure Doctor\n")
    # 1. Exporters & registry policy
    missing_exp = [e for e in reg_exporters if e not in EXPORTERS]
    if missing_exp:
        errors.append(f"Missing exporters: {missing_exp}")
    policy_violations = [d.id for d in devs if d.store_account_required or d.dev_account_required]
    if policy_violations:
        errors.append(f"Non-zero-store profiles: {policy_violations}")
    print(f"  [OK] Exporters registered: {len(EXPORTERS)} ({', '.join(sorted(EXPORTERS))})")
    print(f"  [OK] Target profiles:      {len(devs)} active across {len(reg_exporters)} ecosystems ({total_models} models)")
    print(f"  [OK] Direct install:       {len(devs)}/{len(devs)} profiles verified ({len(policy_violations)} violations)")

    # 2. Catalog / faces / previews parity
    repo_dirs = sorted(p.name for p in FACES_DIR.iterdir() if p.is_dir()) if FACES_DIR.is_dir() else []
    cat_slugs = sorted(f.slug for f in CURATED_FACES)
    if repo_dirs != cat_slugs:
        errors.append(f"Catalog/faces mismatch: {set(repo_dirs) ^ set(cat_slugs)}")
    total_bins = sum(len(available_languages_for_face(f.slug)) for f in CURATED_FACES)
    p_round = list((REPO_ROOT / "previews" / "round").glob("*.png"))
    p_rect = list((REPO_ROOT / "previews" / "rect").glob("*.png"))
    p_pill = list((REPO_ROOT / "previews" / "pill").glob("*.png"))
    if any(len(lst) != len(CURATED_FACES) for lst in (p_round, p_rect, p_pill)):
        errors.append(
            f"Preview count mismatch: round={len(p_round)}, rect={len(p_rect)}, pill={len(p_pill)}, faces={len(CURATED_FACES)}"
        )
    print(
        f"  [OK] Catalog parity:       {len(CURATED_FACES)} faces, {total_bins} EN/TR binaries, "
        f"{len(p_round)}/{len(p_rect)}/{len(p_pill)} round/rect/pill previews"
    )

    # 3. Local toolchain info
    miwtool_ok = (REPO_ROOT / ".tools" / "refs" / "miwtool" / "main.py").is_file()
    print(f"  [{'OK' if miwtool_ok else 'WARN'}] Python runtime:      {sys.executable} (miwtool={'found' if miwtool_ok else 'missing'})")
    opt_tools = {name: bool(shutil.which(name)) for name in ("aapt2", "apksigner", "monkeyc", "pebble", "adb")}
    opt_summary = ", ".join(f"{k}={'yes' if v else 'no'}" for k, v in opt_tools.items())
    print(f"  [INFO] Optional SDKs:      {opt_summary}")

    if errors:
        print("\nFAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("\nALL CHECKS PASSED.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="klokfaces",
        description="Klokfaces — Multi-Smartwatch Watchface Studio & Cross-Compiler",
    )
    sub = ap.add_subparsers(dest="command", required=False)

    p_create = sub.add_parser("create", help="Interactive terminal creator (pick device, face, language & custom text)")
    p_create.add_argument("--out", default=str(DEFAULT_DIST_ROOT / "custom"), help="Output directory (default: dist/custom)")

    sub.add_parser("faces", help="List all 95 curated watchfaces and available EN/TR variants")

    p_targets = sub.add_parser("targets", help="List all 50 store-free target profiles (166 models, 12 ecosystems)")
    p_targets.add_argument("--exporter", help="Filter by exporter type (e.g. zepp-zpk, huawei-hwt, wear-os-wff)")

    sub.add_parser("doctor", help="Check registry policy, exporter coverage, catalog parity & local toolchains")

    p_build = sub.add_parser("build", help="Compile & package watchfaces for target smartwatches")
    p_build.add_argument("--face", default="all", help="Face slug, comma-separated slugs, or 'all' (default: all)")
    p_build.add_argument(
        "--target",
        default="direct",
        help="Target ID(s), 'direct', 'project', 'ecosystems' (12 flagships), 'exporter:<name>', or 'all' (default: direct)",
    )
    p_build.add_argument("--lang", choices=["en", "tr", "all"], default="all", help="Locale variant (default: all)")
    p_build.add_argument("--locale", help=f"Built-in locale ({', '.join(LOCALE_ORDER)}) or 'custom'")
    p_build.add_argument("--header", help="Custom top header word (1-4 chars) for Drum watchfaces")
    p_build.add_argument("--weekdays", help="7 comma-separated weekdays Mon..Sun (Drum / Calendar / Weekday / HUD)")
    p_build.add_argument("--weather", help="7 comma-separated weather labels: Clear,Partly Cloudy,Cloudy,Storm,Rainy,Snowy,Foggy")
    p_build.add_argument("--month-name", help="Custom month label override for Calendar watchfaces")
    p_build.add_argument("--month", type=int, choices=range(1, 13), metavar="1-12", help="Month number 1-12 (Calendar)")
    p_build.add_argument("--year", type=int, help="Custom year override (Drum / Calendar)")
    p_build.add_argument("--out", default=str(DEFAULT_DIST_ROOT), help="Output directory (default: dist)")
    p_build.add_argument("--workers", type=int, default=4, help="Parallel worker processes (default: 4)")
    p_build.add_argument("--quiet", action="store_true", help="Suppress per-package log lines")

    p_sheet = sub.add_parser("sheet", help="Render multi-device Active + AOD visual comparison sheet")
    p_sheet.add_argument("--face", required=True, help="Watchface slug (e.g. minimal_60, bauhaus_white, azure_sweep, terracotta, retro_film)")
    p_sheet.add_argument("--lang", choices=["en", "tr"], default="tr", help="Preferred language variant")
    p_sheet.add_argument("--all-ecosystems", action="store_true", help="Render all 12 store-free ecosystems (3x4 grid)")
    p_sheet.add_argument("--out", help="Optional output PNG path")

    p_site = sub.add_parser("site", help="Generate zero-backend static Web Distribution Hub (GitHub Pages ready)")
    p_site.add_argument("--out", default=str(REPO_ROOT / "dist" / "site"), help="Output site directory")
    p_site.add_argument("--dist", default=str(DEFAULT_DIST_ROOT), help="Dist directory containing built packages")
    p_site.add_argument("--copy-packages", action="store_true", help="Copy built packages directly into site/packages/")

    p_zepp = sub.add_parser("serve-zepp", help="Serve a Zepp OS .zpk over LAN with scannable Developer Mode QR code")
    p_zepp.add_argument("--file", required=True, help="Path to compiled .zpk package")
    p_zepp.add_argument("--host", help="Override LAN IP address")
    p_zepp.add_argument("--port", type=int, default=8765, help="HTTP port (default: 8765)")

    p_up = sub.add_parser("upload", help="Direct BLE upload for Redmi Watch 2 Lite / Watch 2 / POCO Watch (.bin)")
    p_up.add_argument("--file", required=True, help="Path to .bin watchface")
    p_up.add_argument("--address", default="auto", help="BLE address or 'auto' (default: auto)")
    p_up.add_argument("--auth-key", help="32-char hex Xiaomi Auth Key (or set REDMI_WATCH_AUTH_KEY)")

    return ap


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        return run_interactive_creator()
    if args.command == "create":
        return run_interactive_creator(out_dir=Path(args.out).resolve())
    dispatch = {
        "faces": _cmd_faces,
        "targets": _cmd_targets,
        "doctor": _cmd_doctor,
        "build": _cmd_build,
        "sheet": _cmd_sheet,
        "site": _cmd_site,
        "serve-zepp": _cmd_serve_zepp,
        "upload": _cmd_upload,
    }
    return dispatch[args.command](args)
