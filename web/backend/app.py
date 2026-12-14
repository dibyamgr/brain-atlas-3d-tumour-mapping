"""Step 6a: Brain Atlas web API (FastAPI).

The browser asks this small server for scans, labels, predictions and scores.
It never sends real patient data anywhere: it only reads the public dataset
on your own computer, and uploads are processed locally.

Run from the project folder (with .venv active):
    uvicorn web.backend.app:app --reload --port 8000
Then open http://127.0.0.1:8000/docs to try every endpoint by hand.

Educational project. Not for medical use.
"""
import json
import re
import shutil
import uuid
from functools import lru_cache
from pathlib import Path

import nibabel as nib
import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse

from brain_atlas.atlas import load_lobe_info, lobe_breakdown
from brain_atlas.meshes import build_scene
from brain_atlas.inference import load_model, pick_device, predict_labels, region_report

# ---- Where things live (all relative to the project folder) --------------
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "raw" / "Task01_BrainTumour"
PRED = ROOT / "outputs" / "predictions"
CACHE = ROOT / "outputs" / "web_cache"        # single-channel files made for the browser
UPLOADS = ROOT / "outputs" / "uploads"
MODEL = ROOT / "models" / "best_model.pt"
ATLAS = ROOT / "data" / "atlas"             # built by scripts/build_lobe_atlas.py

CHANNELS = {"flair": 0, "t1": 1, "t1gd": 2, "t2": 3}       # order from dataset.json
OVERLAYS = {"reference", "prediction", "agreement"}
MAX_UPLOAD_MB = 300

# Case ids must match one of these exact patterns. This blocks "path traversal"
# attacks like asking for ../../secret.txt through the URL.
CASE_ID = re.compile(r"^(BRATS_\d{3}|upload_[0-9a-f]{12})$")

app = FastAPI(title="Brain Atlas API", version="0.1.0",
              description="Educational brain tumour segmentation explorer. Not for medical use.")
app.add_middleware(GZipMiddleware, minimum_size=1000)   # meshes shrink ~3x when gzipped


# ---- Helpers ---------------------------------------------------------------
def check_case_id(case_id: str) -> str:
    if not CASE_ID.fullmatch(case_id):   # fullmatch: "BRATS_001\n" is rejected too
        raise HTTPException(status_code=400, detail="Invalid case id")
    return case_id


def paths_for(case_id: str) -> dict:
    """Where the image, reference labels and prediction for a case are stored."""
    if case_id.startswith("upload_"):
        folder = UPLOADS / case_id
        return {"image": folder / "image.nii.gz", "reference": None,
                "prediction": folder / "prediction.nii.gz"}
    return {"image": DATA / "imagesTr" / f"{case_id}.nii.gz",
            "reference": DATA / "labelsTr" / f"{case_id}.nii.gz",
            "prediction": PRED / f"{case_id}_pred.nii.gz"}


def agreement_labels(pred, ref):
    """1 = match, 2 = false alarm (model only), 3 = missed (experts only), whole tumour."""
    P, R = pred > 0, ref > 0
    agree = np.zeros(P.shape, dtype=np.uint8)
    agree[P & R] = 1
    agree[P & ~R] = 2
    agree[~P & R] = 3
    return agree


def read_labels(path):
    return np.asarray(nib.load(path).dataobj).astype(np.uint8) if path and path.exists() else None


@lru_cache(maxsize=1)
def get_model():
    """Load the model once, the first time it is needed (lazy loading + caching)."""
    if not MODEL.exists():
        raise HTTPException(status_code=503, detail="No model found at models/best_model.pt")
    device = pick_device()
    return load_model(MODEL, device), device


@lru_cache(maxsize=1)
def get_atlas():
    """Load the lobe map and its names once. None if the atlas hasn't been built."""
    info = load_lobe_info(ATLAS / "lobes.json")
    if info is None or not (ATLAS / "lobes.nii.gz").exists():
        return None
    lobes = np.asarray(nib.load(ATLAS / "lobes.nii.gz").dataobj).astype(np.uint8)
    names = {item["value"]: item["name"] for item in info["lobes"]}
    return lobes, names


# ---- Endpoints ---------------------------------------------------------------
@app.get("/api/health")
def health():
    return {"status": "ok", "model_available": MODEL.exists()}


@app.get("/api/atlas")
def atlas_info():
    """Lobe names, colours and 3D label pins (from data/atlas/lobes.json)."""
    info = load_lobe_info(ATLAS / "lobes.json")
    if info is None:
        raise HTTPException(404, "Lobe atlas not built. Run: python scripts/build_lobe_atlas.py")
    return info


@app.get("/api/atlas/lobes.nii.gz")
def atlas_volume():
    """The lobe map itself, one number per voxel, on the same grid as the scans."""
    path = ATLAS / "lobes.nii.gz"
    if not path.exists():
        raise HTTPException(404, "Lobe atlas not built. Run: python scripts/build_lobe_atlas.py")
    return FileResponse(path, media_type="application/gzip")


@app.get("/api/cases")
def list_cases():
    """Every scan the browser can open: dataset cases on this computer plus uploads."""
    cases = []
    for img in sorted((DATA / "imagesTr").glob("BRATS_*.nii.gz")):   # skips ._ Mac files
        case_id = img.name.replace(".nii.gz", "")
        cases.append({"id": case_id, "source": "dataset", "has_reference": True,
                      "has_prediction": (PRED / f"{case_id}_pred.nii.gz").exists()})
    for folder in sorted(UPLOADS.glob("upload_*")):
        cases.append({"id": folder.name, "source": "upload", "has_reference": False,
                      "has_prediction": (folder / "prediction.nii.gz").exists()})
    return cases


@app.get("/api/cases/{case_id}/volumes/{kind}.nii.gz")
def get_volume(case_id: str, kind: str):
    """Send one 3D volume to the browser: an MRI type, or a label overlay."""
    case_id = check_case_id(case_id)
    p = paths_for(case_id)
    if not p["image"].exists():
        raise HTTPException(404, "Case not found")
    CACHE.mkdir(parents=True, exist_ok=True)
    out = CACHE / f"{case_id}_{kind}.nii.gz"

    if kind in CHANNELS:
        # The browser viewer wants one 3D image, so we cut one channel out of the 4D file
        if not out.exists():
            image = nib.load(p["image"])
            data = np.asarray(image.dataobj[..., CHANNELS[kind]], dtype=np.float32)
            nib.save(nib.Nifti1Image(data, image.affine), out)
        return FileResponse(out, media_type="application/gzip")

    if kind in ("reference", "prediction"):
        src = p[kind]
        if src is None or not src.exists():
            raise HTTPException(404, f"No {kind} for this case")
        return FileResponse(src, media_type="application/gzip")

    if kind == "agreement":
        pred, ref = read_labels(p["prediction"]), read_labels(p["reference"])
        if pred is None or ref is None:
            raise HTTPException(404, "Agreement needs both a prediction and a reference")
        if not out.exists() or out.stat().st_mtime < p["prediction"].stat().st_mtime:
            agree = agreement_labels(pred, ref)
            nib.save(nib.Nifti1Image(agree, nib.load(p["image"]).affine), out)
        return FileResponse(out, media_type="application/gzip")

    raise HTTPException(400, "Unknown volume kind")


SCENES = {"mri", "reference", "prediction", "agreement"}


@app.get("/api/cases/{case_id}/scene/{kind}.bin")
def get_scene(case_id: str, kind: str):
    """Surface meshes for the realistic 3D view: the brain plus tumour (or agreement) shapes.

    Built once with marching cubes (about 2 s), then cached on disk. See brain_atlas/meshes.py
    for the binary layout.
    """
    case_id = check_case_id(case_id)
    if kind not in SCENES:
        raise HTTPException(400, "Unknown scene kind")
    p = paths_for(case_id)
    if not p["image"].exists():
        raise HTTPException(404, "Case not found")
    needs = {"mri": [], "reference": ["reference"], "prediction": ["prediction"],
             "agreement": ["reference", "prediction"]}[kind]
    sources = [p[n] for n in needs]
    if any(s is None or not s.exists() for s in sources):
        raise HTTPException(404, f"No {kind} labels for this case")

    CACHE.mkdir(parents=True, exist_ok=True)
    out = CACHE / f"{case_id}_scene_{kind}.bin"
    inputs = [p["image"], *sources, ATLAS / "lobes.nii.gz"]
    newest = max(f.stat().st_mtime for f in inputs if f.exists())
    if not out.exists() or out.stat().st_mtime < newest:
        if kind == "agreement":
            labels = agreement_labels(read_labels(p["prediction"]), read_labels(p["reference"]))
        else:
            labels = read_labels(sources[0]) if sources else None
        atlas = get_atlas()
        out.write_bytes(build_scene(nib.load(p["image"]), labels, kind,
                                    atlas[0] if atlas else None))
    return FileResponse(out, media_type="application/octet-stream")


@app.get("/api/cases/{case_id}/summary")
def case_summary(case_id: str):
    """Volumes, Dice scores and rough location (side and lobes) of the tumour for one case."""
    case_id = check_case_id(case_id)
    p = paths_for(case_id)
    if not p["image"].exists():
        raise HTTPException(404, "Case not found")
    image = nib.load(p["image"])
    voxel_ml = float(np.prod(image.header.get_zooms()[:3])) / 1000
    pred, ref = read_labels(p["prediction"]), read_labels(p["reference"])

    # Which side of the brain? Use the centre of the whole tumour in millimetres.
    # In RAS orientation, +x points to the patient's Right.
    source = ref if ref is not None else pred
    location = None
    if source is not None and (source > 0).any():
        centre_vox = np.argwhere(source > 0).mean(axis=0)
        centre_mm = nib.affines.apply_affine(image.affine, centre_vox)
        brain_mid = nib.affines.apply_affine(
            image.affine, np.argwhere(np.asarray(image.dataobj[..., 0]) > 0).mean(axis=0))
        side = "right" if centre_mm[0] > brain_mid[0] else "left"
        location = {"hemisphere": side, "centre_mm": [round(float(v), 1) for v in centre_mm],
                    "lobes": None,
                    "based_on": "experts" if ref is not None else "model"}
        # Which lobes does the tumour touch? Only if the atlas is built and on the same grid.
        atlas = get_atlas()
        if atlas is not None and atlas[0].shape == source.shape:
            location["lobes"] = lobe_breakdown(source > 0, atlas[0], atlas[1])

    return {
        "id": case_id,
        "shape": list(image.shape[:3]),
        "voxel_mm": [float(v) for v in image.header.get_zooms()[:3]],
        "has_reference": ref is not None,
        "has_prediction": pred is not None,
        "regions": region_report(pred, ref, voxel_ml) if (pred is not None or ref is not None) else None,
        "location": location,
    }


@app.post("/api/upload")
async def upload_scan(file: UploadFile = File(...)):
    """Upload a 4-channel NIfTI (FLAIR, T1, T1gd, T2), run the model, return the new case id."""
    if not file.filename.endswith((".nii", ".nii.gz")):
        raise HTTPException(400, "Please upload a .nii or .nii.gz file")
    content = await file.read()
    if len(content) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File larger than {MAX_UPLOAD_MB} MB")

    case_id = f"upload_{uuid.uuid4().hex[:12]}"     # random id: nobody can guess it
    folder = UPLOADS / case_id
    folder.mkdir(parents=True)
    suffix = ".nii.gz" if file.filename.endswith(".gz") else ".nii"
    raw = folder / f"original{suffix}"
    raw.write_bytes(content)

    try:
        # Check the data contract before doing any work
        image = nib.load(raw)
        if image.ndim != 4 or image.shape[3] != 4:
            raise HTTPException(422, f"Expected 4 MRI types (x, y, z, 4), got shape {image.shape}")
        data = image.get_fdata(dtype=np.float32)      # read everything into memory once
        nib.save(nib.Nifti1Image(data, image.affine), folder / "image.nii.gz")

        model, device = get_model()
        pred = predict_labels(data, model, device)
        nib.save(nib.Nifti1Image(pred, image.affine), folder / "prediction.nii.gz")
    except Exception:
        shutil.rmtree(folder)        # don't leave half-finished uploads behind
        raise
    finally:
        raw.unlink(missing_ok=True)  # the original upload is no longer needed

    (folder / "info.json").write_text(json.dumps({"original_name": file.filename}))
    return {"id": case_id}
