"""Run the trained model on a 4-channel brain MRI.

This is shared by scripts/predict_case.py (command line) and web/backend/app.py
(web API), so both always predict in exactly the same way. Keeping it in one
place is the DRY principle: Don't Repeat Yourself.
"""
from pathlib import Path

import numpy as np
import torch
from monai.inferers import sliding_window_inference
from monai.networks.nets import SegResNet
from monai.transforms import NormalizeIntensity

# What each label number means (same as dataset.json)
LABELS = {1: "Edema", 2: "Non-enhancing tumour", 3: "Enhancing tumour"}
# The 3 nested regions doctors use, as lists of label numbers
REGIONS = {"WT": [1, 2, 3], "TC": [2, 3], "ET": [3]}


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
    model.load_state_dict(torch.load(Path(path), map_location=device))
    return model.to(device).eval()      # eval = measuring mode (dropout switched off)


def regions_to_labels(tc, wt, et):
    """Turn the 3 overlapping yes/no maps back into one label map (0-3).

    Paint from the outside in: whole tumour = 1 (edema), then core = 2,
    then enhancing = 3 on top.
    """
    labels = np.zeros(wt.shape, dtype=np.uint8)
    labels[wt] = 1
    labels[tc] = 2
    labels[et] = 3
    return labels


def predict_labels(image_4d, model, device, roi=96):
    """Predict a label map (x, y, z) from a 4-channel scan (x, y, z, 4)."""
    img = torch.from_numpy(np.moveaxis(image_4d.astype(np.float32), -1, 0))   # channels first
    img = NormalizeIntensity(nonzero=True, channel_wise=True)(img)            # same as training
    with torch.no_grad():
        # The model looks at overlapping cubes and the answers are stitched together.
        logits = sliding_window_inference(img[None].to(device), roi_size=(roi,) * 3,
                                          sw_batch_size=1, predictor=model, overlap=0.5)
    masks = (torch.sigmoid(logits[0]) > 0.5).cpu().numpy()     # TC, WT, ET yes/no maps
    # Common sense: a tumour can't be in the air outside the head.
    masks &= (img != 0).any(dim=0).numpy()
    return regions_to_labels(tc=masks[0], wt=masks[1], et=masks[2])


def dice(a, b):
    """Overlap score between two yes/no maps. Both empty counts as a perfect 1.0."""
    total = a.sum() + b.sum()
    return 1.0 if total == 0 else float(2 * (a & b).sum() / total)


def region_report(pred, truth, voxel_ml):
    """Volumes (mL) and Dice for each region. truth may be None (uploaded scans)."""
    report = {}
    for name, labels in {**REGIONS, "ED": [1]}.items():
        p = np.isin(pred, labels) if pred is not None else None
        t = np.isin(truth, labels) if truth is not None else None
        report[name] = {
            "pred_ml": round(float(p.sum() * voxel_ml), 1) if p is not None else None,
            "ref_ml": round(float(t.sum() * voxel_ml), 1) if t is not None else None,
            "dice": round(dice(p, t), 3) if p is not None and t is not None else None,
        }
    return report
