#!/usr/bin/env python3
"""
Generate neutral multi-shape dial previews for all 95 curated watchfaces across
all 3 smartwatch form factors (zero single-brand chassis bias):
  - previews/round/<Preview_Name>.png  (360x360, adapted from amazfit-round-466)
  - previews/rect/<Preview_Name>.png   (336x400, adapted from xiaomi-redmi-watch-5)
  - previews/pill/<Preview_Name>.png   (180x442, adapted from xiaomi-band-10)
"""

from __future__ import annotations

import concurrent.futures
import sys
import time
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from klokfaces.core.catalog import CURATED_FACES, FaceCatalogEntry, TargetDeviceProfile, load_device_registry, load_face_ir
from klokfaces.core.layout import adapt_face_to_target

SHAPE_PROFILES: tuple[tuple[str, str, tuple[int, int]], ...] = (
    ("round", "amazfit-round-466", (360, 360)),
    ("rect", "xiaomi-redmi-watch-5", (336, 400)),
    ("pill", "xiaomi-band-10", (180, 442)),
)


def _render_face_shapes(
    entry: FaceCatalogEntry,
    dev_map: dict[str, TargetDeviceProfile],
    out_root: Path,
) -> list[Path]:
    src_ir = load_face_ir(entry.slug, lang="en")
    written: list[Path] = []
    for shape_name, target_id, out_size in SHAPE_PROFILES:
        dev = dev_map[target_id]
        adapted = adapt_face_to_target(src_ir, dev, aod=False)
        img = adapted.mockup_image.convert("RGBA")
        if img.size != out_size:
            img = img.resize(out_size, Image.Resampling.LANCZOS)
        dst = out_root / shape_name / f"{entry.preview_name}.png"
        dst.parent.mkdir(parents=True, exist_ok=True)
        img.save(dst, optimize=True)
        written.append(dst)
    return written


def main() -> int:
    t0 = time.perf_counter()
    dev_map = {d.id: d for d in load_device_registry()}
    out_root = REPO_ROOT / "previews"
    for shape_name, _, _ in SHAPE_PROFILES:
        (out_root / shape_name).mkdir(parents=True, exist_ok=True)

    total = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futs = [pool.submit(_render_face_shapes, entry, dev_map, out_root) for entry in CURATED_FACES]
        for fut in concurrent.futures.as_completed(futs):
            total += len(fut.result())

    dt = time.perf_counter() - t0
    print(f"Generated {total} multi-shape previews ({len(CURATED_FACES)} faces × 3 shapes) in {dt:.1f}s -> {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
