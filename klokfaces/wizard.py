"""
Lightweight Zero-Dependency Interactive Terminal Watchface Creator (`python3 -m klokfaces create`).

Walks a user through 4 quick terminal steps with instant search and sensible defaults:
  1. Choose smartwatch family & exact device profile (or type a model search like 'balance' / 'ultra')
  2. Choose watchface collection & design (or type a search like 'crimson' / 'mint' / 'desk')
  3. Pick language preset (EN, TR, DE, FR, ES, IT, PT, NL, PL, RU, EL, JA, KO, ZH, AR)
     or enter custom words (automatically skipped for language-free dials like Bauhaus & Industrial)
  4. Generate the ready-to-install package + mockup and print the store-free install guide
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

from klokfaces.core.catalog import (
    CURATED_FACES,
    FaceCatalogEntry,
    TargetDeviceProfile,
    available_languages_for_face,
    load_device_registry,
)
from klokfaces.core.locales import (
    BUILTIN_LOCALES,
    LOCALE_ORDER,
    LocaleCustomization,
    clip_drum_word,
    face_text_kind,
    fw_dow_to_mon_to_sun,
    mon_to_sun_to_fw_dow,
)
from klokfaces.exporters import DEFAULT_DIST_ROOT, export_face_for_target

DEVICE_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Xiaomi & Redmi — HyperOS & Vela", ("miwtool-bin", "easyface-fprj")),
    ("Amazfit & Huawei — Zepp OS & HarmonyOS", ("zepp-zpk", "huawei-hwt")),
    ("Wear OS, Apple Watch, Garmin & Tizen", ("wear-os-wff", "clockology", "garmin-ciq", "watchmaker")),
    ("Open-Source, E-Paper & Universal Web", ("pebble-pbw", "banglejs", "asteroidos", "web-standalone")),
)


def _group_faces(entries: list[FaceCatalogEntry]) -> list[tuple[str, list[FaceCatalogEntry]]]:
    """Partition curated watchfaces cleanly into named collections without duplicates or omissions."""
    assigned: set[str] = set()
    grouped: list[tuple[str, list[FaceCatalogEntry]]] = []
    # Explicit exact match ordering mirroring README collections
    specs: list[tuple[str, Callable[[FaceCatalogEntry], bool]]] = [
        ("Bauhaus Daytime", lambda f: f.slug.startswith("bauhaus_") and "lume" not in f.slug and f.slug != "bauhaus_hourly_dark"),
        ("Bauhaus Night Lume", lambda f: f.slug.startswith("bauhaus_lume_") or f.slug == "bauhaus_hourly_dark"),
        ("Drum Daytime", lambda f: f.slug.startswith("drum_day_") or f.slug == "drum_hourly_light"),
        ("Drum Dark", lambda f: f.slug.startswith("drum_") and not f.slug.startswith("drum_day_") and f.slug != "drum_hourly_light"),
        ("Monochrome Dark Calendar", lambda f: f.slug.startswith("calendar_")),
        ("Industrial Clocks", lambda f: f.slug.startswith("desk_")),
        ("Classic & Luxury", lambda f: f.slug in ("diver_light", "diver_indigo", "riviera_maritime", "clipper")),
        ("3D Companions & Character Faces", lambda f: f.slug in ("silk_ribbon", "octopus", "cozy_plush", "memoji", "terracotta", "sunny_prism", "orb_bot", "polka_arms")),
        ("Minimal, Sport & Retro Utility", lambda f: f.slug in ("minimal_60", "numerals_duo", "azure_sweep", "ultratr", "actanalog", "utility", "retro_film")),
    ]
    for label, pred in specs:
        items = [f for f in entries if f.slug not in assigned and pred(f)]
        if items:
            assigned.update(f.slug for f in items)
            grouped.append((label, items))
    leftover = [f for f in entries if f.slug not in assigned]
    if leftover:
        grouped.append(("Other", leftover))
    return grouped


def _prompt(input_fn: Callable[[str], str], msg: str) -> str:
    return input_fn(msg).strip()


def _choose_device(
    devices: list[TargetDeviceProfile],
    input_fn: Callable[[str], str],
    output_fn: Callable[[str], None],
) -> Optional[TargetDeviceProfile]:
    output_fn("\n[1/4] Select your smartwatch (enter a number OR type a search like 'balance', 'ultra', 'band 10'):")
    for idx, (label, exps) in enumerate(DEVICE_GROUPS, start=1):
        cnt = sum(1 for d in devices if d.exporter in exps)
        output_fn(f"  {idx}. {label} ({cnt} profiles)")
    output_fn("  q. Quit")

    raw = _prompt(input_fn, "Device group or search [1]: ")
    if raw.lower() == "q":
        return None
    if raw == "":
        raw = "1"

    candidates: list[TargetDeviceProfile]
    if raw.isdigit() and 1 <= int(raw) <= len(DEVICE_GROUPS):
        exps = DEVICE_GROUPS[int(raw) - 1][1]
        candidates = [d for d in devices if d.exporter in exps]
    else:
        q = raw.lower()
        candidates = [
            d for d in devices
            if q in d.id.lower() or q in d.model.lower() or q in d.brand.lower()
            or any(q in m.lower() for m in d.compatible_models)
        ]
        if not candidates:
            output_fn(f"  No devices matched '{raw}'. Showing all {len(devices)} profiles.")
            candidates = devices

    if len(candidates) == 1:
        output_fn(f"  -> Selected: {candidates[0].model} ({candidates[0].width}x{candidates[0].height} {candidates[0].shape})")
        return candidates[0]

    output_fn("")
    for idx, d in enumerate(candidates, start=1):
        output_fn(f"  {idx:>2}. {d.model:<44} {d.width}x{d.height} {d.shape:<5} [{d.exporter}]")
    while True:
        pick = _prompt(input_fn, f"Choose device [1-{len(candidates)}, default 1]: ")
        if pick.lower() == "q":
            return None
        if pick == "":
            return candidates[0]
        if pick.isdigit() and 1 <= int(pick) <= len(candidates):
            return candidates[int(pick) - 1]
        output_fn(f"  Please enter a number between 1 and {len(candidates)} (or 'q').")


def _choose_face(
    input_fn: Callable[[str], str],
    output_fn: Callable[[str], None],
) -> Optional[FaceCatalogEntry]:
    grouped = _group_faces(list(CURATED_FACES))
    output_fn("\n[2/4] Select a watchface collection (enter a number OR search like 'crimson', 'mint', 'desk'):")
    for idx, (label, items) in enumerate(grouped, start=1):
        output_fn(f"  {idx}. {label} ({len(items)})")
    output_fn("  q. Quit")

    raw = _prompt(input_fn, "Collection or search [1]: ")
    if raw.lower() == "q":
        return None
    if raw == "":
        raw = "1"

    candidates: list[FaceCatalogEntry]
    if raw.isdigit() and 1 <= int(raw) <= len(grouped):
        candidates = grouped[int(raw) - 1][1]
    else:
        q = raw.lower()
        candidates = [
            f for f in CURATED_FACES
            if q in f.slug.lower() or q in f.title.lower() or q in f.category.lower()
        ]
        if not candidates:
            output_fn(f"  No watchfaces matched '{raw}'. Showing Bauhaus Daytime.")
            candidates = grouped[0][1]

    if len(candidates) == 1:
        output_fn(f"  -> Selected: {candidates[0].title} ({candidates[0].slug})")
        return candidates[0]

    output_fn("")
    for idx, f in enumerate(candidates, start=1):
        output_fn(f"  {idx:>2}. {f.title:<26} ({f.slug})")
    while True:
        pick = _prompt(input_fn, f"Choose watchface [1-{len(candidates)}, default 1]: ")
        if pick.lower() == "q":
            return None
        if pick == "":
            return candidates[0]
        if pick.isdigit() and 1 <= int(pick) <= len(candidates):
            return candidates[int(pick) - 1]
        output_fn(f"  Please enter a number between 1 and {len(candidates)} (or 'q').")


def _choose_locale(
    face: FaceCatalogEntry,
    input_fn: Callable[[str], str],
    output_fn: Callable[[str], None],
) -> tuple[str, Optional[LocaleCustomization]]:
    kind = face_text_kind(face.slug)
    if kind is None:
        avail = available_languages_for_face(face.slug)
        if len(avail) > 1:
            output_fn("\n[3/4] Select language:")
            output_fn("  1. English (en)")
            output_fn("  2. Türkçe (tr)")
            pick = _prompt(input_fn, "Language [1]: ")
            return ("tr" if pick == "2" else "en"), None
        output_fn("\n[3/4] This watchface is language-free — skipping text step.")
        return "en", None

    output_fn("\n[3/4] Select language preset or write your own words:")
    for idx, code in enumerate(LOCALE_ORDER, start=1):
        p = BUILTIN_LOCALES[code]
        if kind == "drum":
            sample = f"{p.drum_header} / {' '.join(fw_dow_to_mon_to_sun(p.drum_weekdays)[:3])}..."
        elif kind == "calendar":
            sample = f"{p.calendar_months[0]} / {' '.join(p.calendar_weekdays)}"
        elif kind == "weekday":
            sample = " ".join(fw_dow_to_mon_to_sun(p.short_weekdays)[:4]) + "..."
        elif kind == "weather":
            sample = " / ".join(p.weather_labels[:3]) + "..."
        else:
            sample = f"{' '.join(fw_dow_to_mon_to_sun(p.short_weekdays)[:2])} · {p.short_months[0]} · {p.weather_labels[0]}"
        output_fn(f"  {idx:>2}. {p.name:<12} ({code})  — {sample}")
    custom_idx = len(LOCALE_ORDER) + 1
    output_fn(f"  {custom_idx:>2}. Custom       (enter your own words)")

    pick = _prompt(input_fn, f"Choice [1-{custom_idx}, default 1]: ")
    is_custom_mode = False
    base_code = "en"
    if pick.isdigit():
        n = int(pick)
        if 1 <= n <= len(LOCALE_ORDER):
            base_code = LOCALE_ORDER[n - 1]
        elif n == custom_idx:
            base_code = "custom"
            is_custom_mode = True
    elif pick.lower() in BUILTIN_LOCALES:
        base_code = pick.lower()
    elif pick.lower() == "custom":
        base_code = "custom"
        is_custom_mode = True

    preset = BUILTIN_LOCALES.get(base_code, BUILTIN_LOCALES["en"])
    if not is_custom_mode:
        ans = _prompt(input_fn, "Customize text / year? [y/N]: ").lower()
        if ans not in ("y", "yes", "e", "evet"):
            if base_code in ("en", "tr"):
                return base_code, None
            return base_code, LocaleCustomization(code=base_code)

    drum_header: Optional[str] = None
    drum_weekdays: Optional[tuple[str, ...]] = None
    month_override: Optional[str] = None
    calendar_weekdays: Optional[tuple[str, ...]] = None
    short_weekdays: Optional[tuple[str, ...]] = None
    weather_labels: Optional[tuple[str, ...]] = None
    month_num: Optional[int] = None
    year_val: Optional[int] = None

    if kind == "drum":
        raw_hdr = _prompt(input_fn, f"Top header word [{preset.drum_header}]: ")
        if raw_hdr:
            drum_header = clip_drum_word(raw_hdr)
        def_wd_str = ", ".join(fw_dow_to_mon_to_sun(preset.drum_weekdays))
        raw_wd = _prompt(input_fn, f"7 weekdays Mon..Sun, comma-separated [{def_wd_str}]: ")
        if raw_wd:
            parts = [p.strip() for p in raw_wd.split(",") if p.strip()]
            if len(parts) == 7:
                drum_weekdays = mon_to_sun_to_fw_dow(parts)
            else:
                output_fn(f"  Expected 7 comma-separated weekdays; keeping preset ({len(parts)} given).")
    elif kind == "calendar":
        import datetime
        today = datetime.date.today()
        raw_m = _prompt(input_fn, f"Month number 1-12 [{today.month}]: ")
        if raw_m.isdigit() and 1 <= int(raw_m) <= 12:
            month_num = int(raw_m)
        eff_m = month_num or today.month
        def_mname = preset.calendar_months[eff_m - 1]
        raw_mn = _prompt(input_fn, f"Month name [{def_mname}]: ")
        if raw_mn:
            month_override = raw_mn
        def_cwk = ", ".join(preset.calendar_weekdays)
        raw_cwk = _prompt(input_fn, f"7 weekday headers Mon..Sun, comma-separated [{def_cwk}]: ")
        if raw_cwk:
            parts = [p.strip() for p in raw_cwk.split(",") if p.strip()]
            if len(parts) == 7:
                calendar_weekdays = tuple(parts)
            else:
                output_fn(f"  Expected 7 comma-separated headers; keeping preset ({len(parts)} given).")
    elif kind in ("weekday", "hud"):
        def_swd = ", ".join(fw_dow_to_mon_to_sun(preset.short_weekdays))
        raw_swd = _prompt(input_fn, f"7 short weekdays Mon..Sun, comma-separated [{def_swd}]: ")
        if raw_swd:
            parts = [p.strip() for p in raw_swd.split(",") if p.strip()]
            if len(parts) == 7:
                short_weekdays = mon_to_sun_to_fw_dow(parts)
            else:
                output_fn(f"  Expected 7 comma-separated weekdays; keeping preset ({len(parts)} given).")
        if kind == "hud":
            def_wx = ", ".join(preset.weather_labels)
            raw_wx = _prompt(input_fn, f"7 weather labels (Clear..Foggy), comma-separated [{def_wx}]: ")
            if raw_wx:
                wparts = [p.strip() for p in raw_wx.split(",") if p.strip()]
                if len(wparts) == 7:
                    weather_labels = tuple(wparts)
                else:
                    output_fn(f"  Expected 7 comma-separated weather labels; keeping preset ({len(wparts)} given).")
    elif kind == "weather":
        def_wx = ", ".join(preset.weather_labels)
        raw_wx = _prompt(input_fn, f"7 weather labels (Clear..Foggy), comma-separated [{def_wx}]: ")
        if raw_wx:
            wparts = [p.strip() for p in raw_wx.split(",") if p.strip()]
            if len(wparts) == 7:
                weather_labels = tuple(wparts)
            else:
                output_fn(f"  Expected 7 comma-separated weather labels; keeping preset ({len(wparts)} given).")

    if kind in ("drum", "calendar"):
        import datetime
        cur_yr = datetime.date.today().year
        raw_yr = _prompt(input_fn, f"Year [{cur_yr}]: ")
        if raw_yr.isdigit() and 1 <= int(raw_yr) <= 9999:
            year_val = int(raw_yr)

    custom = LocaleCustomization(
        code=base_code,
        drum_header=drum_header,
        drum_weekdays=drum_weekdays,
        calendar_month_override=month_override,
        calendar_weekdays=calendar_weekdays,
        short_weekdays=short_weekdays,
        weather_labels=weather_labels,
        year=year_val,
        month=month_num,
    )
    return base_code, custom


def run_interactive_creator(
    out_dir: Path = DEFAULT_DIST_ROOT / "custom",
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
) -> int:
    """Launch the interactive terminal watchface creator (zero GUI / zero extra dependencies)."""
    devices = load_device_registry()
    output_fn("========================================================")
    output_fn("  Klokfaces — Watchface Creator (Terminal)")
    output_fn(f"  {len(CURATED_FACES)} watchfaces · {len(devices)} profiles · 12 ecosystems")
    output_fn("========================================================")

    while True:
        try:
            dev = _choose_device(devices, input_fn, output_fn)
            if dev is None:
                output_fn("Exited.")
                return 0
            face = _choose_face(input_fn, output_fn)
            if face is None:
                output_fn("Exited.")
                return 0
            base_lang, custom = _choose_locale(face, input_fn, output_fn)

            output_fn(f"\n[4/4] Building '{face.title}' for {dev.model} ...")
            eff_lang = base_lang if base_lang in ("en", "tr") else "en"
            res = export_face_for_target(
                face.slug,
                dev,
                lang=eff_lang,
                dist_root=out_dir,
                custom_locale=custom,
            )
            kb = max(1, res.package_size_bytes // 1024)
            output_fn(f"\n  [OK] Package:    {res.package_path} ({kb} KB)")
            output_fn(f"  [OK] Mockup:     {res.mockup_path}")
            if res.aod_mockup_path:
                output_fn(f"  [OK] AOD Mockup: {res.aod_mockup_path}")
            guide = dev.install_guide_en or dev.install_guide_tr
            if guide:
                output_fn(f"\n  Install ({dev.delivery_tier}): {guide}")

            again = _prompt(input_fn, "\nCreate another watchface? [y/N]: ").lower()
            if again not in ("y", "yes", "e", "evet"):
                return 0
        except (EOFError, KeyboardInterrupt):
            output_fn("\nExited.")
            return 0
