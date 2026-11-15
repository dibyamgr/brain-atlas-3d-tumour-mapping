"""Step 2: open one brain scan and print basic facts about it.

Run from the project folder:
    python scripts/inspect_case.py            # uses BRATS_001
    python scripts/inspect_case.py BRATS_002  # any other case
"""
import sys
from pathlib import Path

import nibabel as nib  # reads NIfTI medical images
import numpy as np     # fast maths on big grids of numbers

DATA = Path("data/raw/Task01_BrainTumour")
LABEL_NAMES = {0: "background", 1: "edema", 2: "non-enhancing tumour", 3: "enhancing tumour"}

case = sys.argv[1] if len(sys.argv) > 1 else "BRATS_003"
image_path = DATA / "imagesTr" / f"{case}.nii.gz"
label_path = DATA / "labelsTr" / f"{case}.nii.gz"

# nib.load only reads the header (the "label on the box"), not the pixels yet.
# This is called lazy loading: fast, and it uses almost no memory.
image = nib.load(image_path)
label = nib.load(label_path)

print(f"Case: {case}")
print("Image shape:", image.shape)  # expect (240, 240, 155, 4): x, y, z, 4 scan types
print("Label shape:", label.shape)  # expect (240, 240, 155): one answer per voxel

# The zooms are the size of one voxel in millimetres.
voxel_mm = image.header.get_zooms()[:3]
print("Voxel size (mm):", tuple(float(v) for v in voxel_mm))

# Now we actually read the label pixels. dataobj keeps the small original
# number type instead of converting everything to big float numbers.
label_data = np.asarray(label.dataobj)

# 1 mL = 1000 cubic millimetres
voxel_ml = float(np.prod(voxel_mm)) / 1000

print("\nWhat the label file contains:")
values, counts = np.unique(label_data, return_counts=True)
for value, count in zip(values, counts):
    name = LABEL_NAMES.get(int(value), "unknown")
    print(f"  {int(value)} {name:<22} {count:>10,} voxels = {count * voxel_ml:8.1f} mL")
