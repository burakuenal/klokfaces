"""
Unified Multi-Platform Watchface Export Orchestrator.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from klokfaces.core.catalog import REPO_ROOT, TargetDeviceProfile, load_face_ir
from klokfaces.core.layout import adapt_face_to_target
from klokfaces.core.locales import LocaleCustomization, use_locale_override
from klokfaces.exporters import (  # noqa: F401
    asteroidos,
    banglejs,
    clockology,
    easyface_fprj,
    garmin_ciq,
    huawei_hwt,
    miwtool_bin,
    pebble_pbw,
    watchmaker,
    wear_os_wff,
    web_standalone,
    zepp_zpk,
)
from klokfaces.exporters.base import EXPORTERS, ExportResult

DEFAULT_DIST_ROOT = REPO_ROOT / "dist"


def export_face_for_target(
    slug: str,
    target: TargetDeviceProfile,
    lang: str = "en",
    dist_root: Path = DEFAULT_DIST_ROOT,
    custom_locale: Optional[LocaleCustomization] = None,
) -> ExportResult:
    """Load `slug` (`lang` or `custom_locale`), adapt Active (+ optional OLED AOD) to `target`, and package."""
    if target.exporter not in EXPORTERS:
        raise KeyError(f"No exporter registered for {target.exporter!r} (target={target.id})")

    src_ir = load_face_ir(slug, lang=lang)
    if custom_locale is not None:
        with use_locale_override(custom_locale):
            active_ir = adapt_face_to_target(src_ir, target, aod=False)
            active_ir.source_path = None
            active_ir.lang = custom_locale.tag()
            aod_ir: Optional[object] = None
            if target.aod_supported and target.exporter != "miwtool-bin":
                aod_ir = adapt_face_to_target(src_ir, target, aod=True)
                aod_ir.lang = custom_locale.tag()
        folder_lang = custom_locale.tag()
    else:
        active_ir = adapt_face_to_target(src_ir, target, aod=False)
        aod_ir = None
        if target.aod_supported and target.exporter != "miwtool-bin":
            aod_ir = adapt_face_to_target(src_ir, target, aod=True)
        folder_lang = src_ir.lang

    out_dir = dist_root / "packages" / target.id / f"{slug}_{folder_lang}"
    return EXPORTERS[target.exporter](active_ir, aod_ir, target, out_dir)
