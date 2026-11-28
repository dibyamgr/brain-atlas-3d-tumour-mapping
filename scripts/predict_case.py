"""Step 5a: run the trained model on one or more scans and save its prediction.

The prediction is saved as a NIfTI label file with the same numbers as the
experts' labels (1 edema, 2 non-enhancing tumour, 3 enhancing tumour), so the
viewer can show both side by side.

Run from the project folder (with .venv active):
    python scripts/predict_case.py BRATS_001
    python scripts/predict_case.py BRATS_001 BRATS_002 --model models/best_model.pt

Educational project. Not for medical use.
"""
import argparse
import json
from pathlib import Path

import nibabel as nib
import numpy as np
import torch
from monai.inferers import sliding_window_inference
from monai.networks.nets import SegResNet
from monai.transforms import NormalizeIntensity

DATA = Path("data/raw/Task01_BrainTumour")
OUT = Path("outputs/predictions")


def pick_device():
    """Use the fastest chip available: NVIDIA GPU, Apple GPU, or plain CPU."""
    if torch.cuda.is_available():
        return torch.device("cuda")
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def load_model(path, device):
    """Build the same network as in training, then load the learned numbers into it."""
    model = SegResNet(blocks_down=[1, 2, 2, 4], blocks_up=[1, 1, 1], init_filters=16,
                      in_channels=4, out_channels=3, dropout_prob=0.2)
    model.load_state_dict(torch.load(path, map_location=device))
    return model.to(device).eval()      # eval = measuring mode (dropout switched off)


def regions_to_labels(tc, wt, et):
    """Turn the 3 overlapping yes/no maps back into one label map (0-3).

    Paint from the outside in: whole tumour = 1 (edema), then core = 2, then
    enhancing = 3 on top. Whatever is left of each layer keeps its number.
    """
    labels = np.zeros(wt.shape, dtype=np.uint8)
    labels[wt] = 1
    labels[tc] = 2
    labels[et] = 3
    return labels


def dice(a, b):
    """Overlap score between two yes/no maps. Both empty counts as a perfect 1.0."""
    total = a.sum() + b.sum()
    return 1.0 if total == 0 else float(2 * (a & b).sum() / total)


def predict(case, model, device, roi):
    image_nii = nib.load(DATA / "imagesTr" / f"{case}.nii.gz")
    # The model was trained on scans in "RAS" orientation; these files already are.
    assert nib.aff2axcodes(image_nii.affine) == ("R", "A", "S"), "unexpected scan orientation"

    img = image_nii.get_fdata(dtype=np.float32)             # (x, y, z, 4)
    img = torch.from_numpy(np.moveaxis(img, -1, 0))         # (4, x, y, z): channels first
    img = NormalizeIntensity(nonzero=True, channel_wise=True)(img)   # same as training

    with torch.no_grad():
        # The model looks at overlapping cubes and the answers are stitched together.
        logits = sliding_window_inference(img[None].to(device), roi_size=roi, sw_batch_size=1,
                                          predictor=model, overlap=0.5)
    masks = (torch.sigmoid(logits[0]) > 0.5).cpu().numpy()  # 3 yes/no maps: TC, WT, ET

    # Post-processing with common sense: a tumour can't be in the air outside the head.
    brain = (img != 0).any(dim=0).numpy()                    # voxels where any MRI type has signal
    masks &= brain
    pred = regions_to_labels(tc=masks[0], wt=masks[1], et=masks[2])

    OUT.mkdir(parents=True, exist_ok=True)
    nib.save(nib.Nifti1Image(pred, image_nii.affine), OUT / f"{case}_pred.nii.gz")

    # Compare with the experts' answer, region by region
    truth = np.asarray(nib.load(DATA / "labelsTr" / f"{case}.nii.gz").dataobj)
    ml = float(np.prod(image_nii.header.get_zooms()[:3])) / 1000
    regions = {"WT": [1, 2, 3], "TC": [2, 3], "ET": [3]}
    report = {"case": case}
    for name, labels in regions.items():
        p, t = np.isin(pred, labels), np.isin(truth, labels)
        report[name] = {"dice": round(dice(p, t), 3),
                        "pred_ml": round(p.sum() * ml, 1), "truth_ml": round(t.sum() * ml, 1)}
    (OUT / f"{case}_scores.json").write_text(json.dumps(report, indent=2))
    return report


def main():
    parser = argparse.ArgumentParser(description="Predict tumour regions for some cases.")
    parser.add_argument("cases", nargs="+", help="case names, e.g. BRATS_001")
    parser.add_argument("--model", default="models/best_model.pt", help="trained weights file")
    parser.add_argument("--roi", type=int, default=96, help="cube size for sliding window")
    args = parser.parse_args()

    device = pick_device()
    print("Device:", device)
    model = load_model(args.model, device)
    for case in args.cases:
        r = predict(case, model, device, (args.roi,) * 3)
        print(f"{case}: " + "  ".join(
            f"{k} Dice {v['dice']:.2f} ({v['pred_ml']} vs {v['truth_ml']} mL)"
            for k, v in r.items() if k != "case"))
    print("Saved to", OUT)


if __name__ == "__main__":
    main()
