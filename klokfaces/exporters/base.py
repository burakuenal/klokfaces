"""
Base interfaces & exporter registry for store-free smartwatch package builders.
"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from klokfaces.core.catalog import TargetDeviceProfile
from klokfaces.core.ir import KlokFaceIR


@dataclass
class ExportResult:
    face_slug: str
    face_title: str
    lang: str
    target_id: str
    target_model: str
    exporter: str
    delivery_tier: str
    package_path: Path
    project_dir: Path
    mockup_path: Path
    aod_mockup_path: Optional[Path] = None
    package_size_bytes: int = 0
    notes: list[str] = field(default_factory=list)


ExporterFn = Callable[[KlokFaceIR, Optional[KlokFaceIR], TargetDeviceProfile, Path], ExportResult]
EXPORTERS: dict[str, ExporterFn] = {}


def register_exporter(name: str) -> Callable[[ExporterFn], ExporterFn]:
    def decorator(fn: ExporterFn) -> ExporterFn:
        EXPORTERS[name] = fn
        return fn

    return decorator


def zip_directory(src_dir: Path, zip_path: Path, exclude_names: set[str] | None = None) -> Path:
    """Create a deterministic, clean ZIP archive from `src_dir`."""
    exclude = exclude_names or set()
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(src_dir.rglob("*")):
            if file_path.is_file() and file_path.name not in exclude and file_path != zip_path:
                arcname = file_path.relative_to(src_dir).as_posix()
                zf.write(file_path, arcname)
    return zip_path
