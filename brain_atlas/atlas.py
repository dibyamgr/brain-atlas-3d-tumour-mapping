"""Brain lobe atlas: which lobes does a tumour touch?

The lobe map (data/atlas/lobes.nii.gz) is built by scripts/build_lobe_atlas.py
from the SRI24 template with LPBA40 labels. The scans in our dataset were
registered to the same SRI24 space, so atlas voxel (x, y, z) is roughly the
same brain spot in every scan. Roughly: tumours push the brain out of shape,
so every answer here is approximate.

Educational project. Not for medical use.
"""
import json
from pathlib import Path

import numpy as np


def load_lobe_info(json_path: Path) -> dict | None:
    """Read lobes.json (names, colours, label pins). None if the atlas isn't built."""
    if not json_path.exists():
        return None
    info = json.loads(json_path.read_text())
    return info if info.get("lobes") else None


def lobe_breakdown(tumour: np.ndarray, lobes: np.ndarray, names: dict[int, str],
                   min_percent: float = 1.0) -> list[dict]:
    """Share of the tumour that falls in each lobe, biggest first.

    tumour: yes/no map of the tumour. lobes: lobe number per voxel (0 = none).
    Returns [{"name": "Left frontal lobe", "percent": 62.5}, ...]. Lobes under
    min_percent are dropped. Tumour outside every lobe is reported as
    "Outside the atlas" (for example deep white matter far from any lobe).
    """
    if tumour.shape != lobes.shape:
        raise ValueError(f"tumour grid {tumour.shape} is not the atlas grid {lobes.shape}")
    total = int(tumour.sum())
    if total == 0:
        return []
    counts = np.bincount(lobes[tumour].astype(np.int64), minlength=max(names, default=0) + 1)
    rows = []
    for value, count in enumerate(counts):
        percent = 100.0 * count / total
        if count == 0 or percent < min_percent:
            continue
        name = names.get(value, "Outside the atlas") if value else "Outside the atlas"
        rows.append({"name": name, "percent": round(percent, 1)})
    return sorted(rows, key=lambda r: r["percent"], reverse=True)
