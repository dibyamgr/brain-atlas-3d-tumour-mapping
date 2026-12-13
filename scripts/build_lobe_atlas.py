"""Step 6b: turn the SRI24 / LPBA40 brain atlas into a simple lobe map.

What this does, in plain words:
  The LPBA40 atlas (on the SRI24 template) names 56 small brain areas, like
  "L superior frontal gyrus". That is too detailed for us, so we group them into
  lobes ("Left frontal lobe", "Right temporal lobe", ...), line the map up with
  our MRI scans, and save it as data/atlas/lobes.nii.gz plus a names file.

Why it works: the BraTS scans in our dataset were already moved ("registered")
into the same SRI24 space, so atlas voxel (x, y, z) is roughly the same brain
spot in every scan. Roughly, because tumours push the brain out of shape.
So every lobe answer in the app is labelled "approximate".

Before you run it:
  1. Download the SRI24 atlas from https://www.nitrc.org/projects/sri24
  2. Unzip it into data/atlas/ (any sub-folder is fine)

Run from the project folder:
    python scripts/build_lobe_atlas.py
    python scripts/build_lobe_atlas.py --atlas data/atlas/sri24/lpba40.nii --labels data/atlas/sri24/lpba40.txt

Atlas licence: CC BY-SA. Cite Rohlfing et al. 2010 (SRI24) and Shattuck et al. 2008 (LPBA40).
"""
import argparse
import json
import re
import sys
from pathlib import Path

import nibabel as nib
import numpy as np
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
ATLAS_DIR = ROOT / "data" / "atlas"
IMAGES = ROOT / "data" / "raw" / "Task01_BrainTumour" / "imagesTr"
FILL_MM = 8        # fill small gaps between atlas areas up to this distance

# ---- 1. Which lobe does each LPBA40 area belong to? ------------------------
# Checked in this order, first match wins ("precuneus" must be found before "cuneus").
LOBE_KEYWORDS = [
    ("frontal lobe",   ["frontal", "precentral", "rectus"]),
    ("parietal lobe",  ["postcentral", "parietal", "supramarginal", "angular", "precuneus"]),
    ("temporal lobe",  ["temporal", "fusiform", "parahippocampal", "hippocampus"]),
    ("occipital lobe", ["occipital", "cuneus", "lingual"]),
    ("insula",         ["insula"]),
    ("cingulate",      ["cingulate"]),
    ("deep grey matter", ["caudate", "putamen", "thalamus", "pallidum"]),
]
MIDLINE = {"cerebellum": "Cerebellum", "brainstem": "Brainstem", "brain stem": "Brainstem"}

# One colour per lobe (left and right share it). Soft colours so tumours stay readable.
LOBE_COLOURS = {
    "frontal lobe": [129, 140, 248], "parietal lobe": [52, 211, 153],
    "temporal lobe": [251, 146, 60], "occipital lobe": [232, 121, 249],
    "insula": [250, 204, 21], "cingulate": [45, 212, 191],
    "deep grey matter": [148, 163, 184], "Cerebellum": [96, 165, 250], "Brainstem": [203, 213, 225],
}


def lobe_for(area_name: str) -> str | None:
    """'L superior frontal gyrus' -> 'Left frontal lobe'. None if we can't tell."""
    name = area_name.lower().replace("_", " ").strip()
    for key, label in MIDLINE.items():
        if key in name:
            return label
    side = None
    if re.match(r"^(l|left)\b", name) or name.endswith((" l", " left")):
        side = "Left"
    elif re.match(r"^(r|right)\b", name) or name.endswith((" r", " right")):
        side = "Right"
    for lobe, words in LOBE_KEYWORDS:
        if any(w in name for w in words):
            return f"{side} {lobe}" if side else lobe.capitalize()
    return None


def read_label_names(path: Path) -> dict[int, str]:
    """Read lines like '21 L superior frontal gyrus' or '21<tab>"L_superior_frontal_gyrus"<tab>255 ...'.

    Tabs, commas, quotes around the name or extra colour columns are all fine.
    """
    names = {}
    for line in path.read_text(errors="ignore").splitlines():
        m = re.match(r"""^\s*(\d+)[\s,;:]+["']?([A-Za-z][A-Za-z _\-]+)""", line)
        if m and int(m.group(1)) > 0:
            names[int(m.group(1))] = m.group(2).strip()
    return names


# ---- 2. Find the files -------------------------------------------------------
def find_files(args):
    atlas = Path(args.atlas) if args.atlas else None
    labels = Path(args.labels) if args.labels else None
    if atlas is None:
        hits = sorted(p for p in ATLAS_DIR.rglob("*") if "lpba40" in p.name.lower()
                      and p.name.lower().endswith((".nii", ".nii.gz")) and not p.name.startswith("._"))
        atlas = hits[0] if hits else None
    if labels is None and atlas is not None:
        hits = sorted(p for p in ATLAS_DIR.rglob("*") if p.suffix.lower() in (".txt", ".csv", ".lut")
                      and "lpba" in p.name.lower() and not p.name.startswith("._"))
        labels = hits[0] if hits else None
    if atlas is None or labels is None:
        found = [str(p.relative_to(ROOT)) for p in ATLAS_DIR.rglob("*") if p.is_file()][:40]
        sys.exit("Could not find the LPBA40 atlas image and its names file in data/atlas/.\n"
                 "Files I can see:\n  " + "\n  ".join(found or ["(none)"]) +
                 "\nRun again with --atlas <image> --labels <names file>, or send these names to your mentor.")
    return atlas, labels


# ---- 3. Line the atlas up with our scans -------------------------------------
def best_flip(atlas_brain: np.ndarray, scan_brain: np.ndarray):
    """Try mirroring each axis and keep whatever overlaps the scan's brain best.
    Left/right look almost the same, so we only flip x if it is clearly better."""
    def dice(a, b):
        return 2 * (a & b).sum() / (a.sum() + b.sum())
    results = {}
    for fx in (False, True):
        for fy in (False, True):
            for fz in (False, True):
                axes = [i for i, f in enumerate((fx, fy, fz)) if f]
                results[(fx, fy, fz)] = dice(np.flip(atlas_brain, axes) if axes else atlas_brain, scan_brain)
    best = max(results, key=results.get)
    no_x = (False, best[1], best[2])
    if best[0] and results[best] - results[no_x] < 0.02:
        best = no_x
    return best, results[best], results


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--atlas", help="LPBA40 label image (.nii or .nii.gz)")
    ap.add_argument("--labels", help="text file with 'number name' lines")
    ap.add_argument("--case", default=None, help="scan used to check alignment (default: first one)")
    args = ap.parse_args()

    atlas_path, labels_path = find_files(args)
    print(f"Atlas image : {atlas_path.relative_to(ROOT)}")
    print(f"Area names  : {labels_path.relative_to(ROOT)}")

    # Turn every area number into a lobe
    areas = read_label_names(labels_path)
    lobe_names = sorted({l for l in (lobe_for(n) for n in areas.values()) if l})
    lobe_value = {name: i + 1 for i, name in enumerate(lobe_names)}
    unknown = [n for n in areas.values() if lobe_for(n) is None]
    print(f"{len(areas)} areas -> {len(lobe_names)} lobes" + (f" (skipped: {', '.join(unknown)})" if unknown else ""))

    # Load atlas in standard RAS orientation
    atlas_img = nib.as_closest_canonical(nib.load(atlas_path))
    area_map = np.asarray(atlas_img.dataobj).astype(np.int32).squeeze()
    lobes = np.zeros(area_map.shape, dtype=np.uint8)
    for number, name in areas.items():
        lobe = lobe_for(name)
        if lobe:
            lobes[area_map == number] = lobe_value[lobe]

    # A scan to line up with
    scans = sorted(p for p in IMAGES.glob("BRATS_*.nii.gz"))
    scan_path = IMAGES / f"{args.case}.nii.gz" if args.case else (scans[0] if scans else None)
    if scan_path is None or not scan_path.exists():
        sys.exit("No scans found in data/raw/Task01_BrainTumour/imagesTr: needed to check alignment.")
    scan = nib.load(scan_path)
    if lobes.shape != scan.shape[:3]:
        sys.exit(f"Atlas grid {lobes.shape} is not the scan grid {scan.shape[:3]}. "
                 "Send this message to your mentor: we need a resampling step.")
    scan_brain = np.asarray(scan.dataobj[..., 0]) > 0

    flips, score, _ = best_flip(lobes > 0, scan_brain)
    axes = [i for i, f in enumerate(flips) if f]
    if axes:
        lobes = np.ascontiguousarray(np.flip(lobes, axes))
    print(f"Alignment with {scan_path.name}: overlap {score:.2f} (1.00 = perfect), mirrored axes: {axes or 'none'}")
    if score < 0.7:
        print("WARNING: overlap is low, the lobe labels may be wrong. Check outputs/atlas_check.png.")

    # Fill thin gaps between areas (white matter LPBA40 leaves unnamed) with the nearest lobe
    _, nearest = ndimage.distance_transform_edt(lobes == 0, return_indices=True)
    dist = ndimage.distance_transform_edt(lobes == 0)
    filled = lobes[tuple(nearest)]
    filled[dist > FILL_MM] = 0
    lobes = filled.astype(np.uint8)

    # Where to pin each 3D label: a point on the outer surface of the lobe
    brain = lobes > 0
    surface = brain & ~ndimage.binary_erosion(brain, iterations=3)
    info = []
    for name, value in lobe_value.items():
        voxels = np.argwhere(lobes == value)
        if len(voxels) == 0:
            continue
        on_surface = np.argwhere((lobes == value) & surface)
        pool = on_surface if len(on_surface) else voxels
        centre = pool.mean(axis=0)
        pin = pool[np.argmin(((pool - centre) ** 2).sum(axis=1))]
        base = name.replace("Left ", "").replace("Right ", "")
        info.append({
            "value": value, "name": name,
            "rgb": LOBE_COLOURS.get(base, LOBE_COLOURS.get(base.lower(), [200, 200, 200])),
            "pin_mm": [round(float(v), 1) for v in nib.affines.apply_affine(scan.affine, pin)],
            "ml": round(len(voxels) * float(np.prod(scan.header.get_zooms()[:3])) / 1000, 1),
        })

    ATLAS_DIR.mkdir(parents=True, exist_ok=True)
    nib.save(nib.Nifti1Image(lobes, scan.affine), ATLAS_DIR / "lobes.nii.gz")
    (ATLAS_DIR / "lobes.json").write_text(json.dumps({
        "source": "SRI24 template with LPBA40 labels, grouped into lobes (approximate)",
        "citation": "Rohlfing et al. 2010, Hum Brain Mapp; Shattuck et al. 2008, NeuroImage. CC BY-SA.",
        "flipped_axes": axes, "alignment_overlap": round(float(score), 3),
        "lobes": info,
    }, indent=2))
    print(f"Saved data/atlas/lobes.nii.gz and data/atlas/lobes.json ({len(info)} lobes)")

    # A picture to check alignment by eye: lobe colours over the scan
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        t1 = np.asarray(scan.dataobj[..., 1], dtype=np.float32)
        z = int(np.argwhere(scan_brain).mean(axis=0)[2])
        rgb = np.zeros(lobes.shape + (4,))
        for item in info:
            rgb[lobes == item["value"]] = [*np.array(item["rgb"]) / 255, 0.45]
        fig, axs = plt.subplots(1, 2, figsize=(9, 4.5))
        for a, title, sl in [(axs[0], "axial", np.s_[:, :, z]), (axs[1], "coronal", np.s_[:, int(t1.shape[1] * 0.45), :])]:
            a.imshow(np.rot90(t1[sl]), cmap="gray")
            a.imshow(np.rot90(rgb[sl]))
            a.set_title(f"{scan_path.stem.replace('.nii', '')} {title}: do the colours sit on the brain?")
            a.axis("off")
        out = ROOT / "outputs" / "atlas_check.png"
        out.parent.mkdir(exist_ok=True)
        fig.savefig(out, dpi=90, bbox_inches="tight")
        print(f"Check picture: {out.relative_to(ROOT)}")
    except ImportError:
        pass


if __name__ == "__main__":
    main()
