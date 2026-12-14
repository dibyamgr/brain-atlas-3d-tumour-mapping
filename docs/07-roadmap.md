# 07 · Roadmap and known issues

> [!WARNING]
> Educational project. Not a medical device. Not for diagnosis.

Effort is my rough estimate in hours. Status: ✅ done · 🔨 in progress · ⏳ planned.

## Now

| Feature | Why | Effort (h) | Status |
| --- | --- | --- | --- |
| Full model swap | Replace the early quick model with the model trained for about 10 h | 2 | ✅ mean WT Dice 0.88 on 5 local cases |
| Test-set evaluation notebook (Step 4c) | The honest final score on the 74 held-out patients | 4 | 🔨 [notebook 03](../notebooks/03_evaluate_test.ipynb) written, not run yet |
| Unit tests + CI (GitHub Actions) | Catch mistakes on every push | 4 | 🔨 tests in `tests/`, CI planned |
| Brain lobe labels in the web app | "Where is the tumour?" in plain words | 4 | ✅ |
| Realistic 3D view (three.js) | A brain that looks real: folds, lighting, glass mode, cut open, hover and click | 10 | ✅ |

## Next

| Feature | Why | Effort (h) | Status |
| --- | --- | --- | --- |
| Model confidence heatmap | Show where the model is unsure, not only yes/no | 6 | ⏳ |
| Before/after slider | Drag to compare model and experts on one slice | 4 | ⏳ |
| Background jobs for uploads | Uploads must not block the API (see [System design](05-system-design.md#planned-upload-flow-background-job)) | 8 | ⏳ |
| Measuring tool | Measure a distance in mm on a slice | 4 | ⏳ |
| PDF report card | One page per case: pictures, volumes, Dice, lobes, disclaimer | 6 | ⏳ |
| Docker + deploy | A public demo link | 10 | ⏳ |
| Accessibility pass | Keyboard use, contrast, screen-reader labels, colour-blind-safe colours | 6 | ⏳ |

## Later

| Feature | Why | Effort (h) | Status |
| --- | --- | --- | --- |
| Compare two models | Side by side, with Dice for each | 8 | ⏳ |
| Fly-through video export | Share a 3D tour as a video | 6 | ⏳ |
| DICOM upload support | Hospitals store scans as DICOM, not NIfTI | 12 | ⏳ |
| Registration for uploads not in SRI24 space | Uploads must line up with the training data and the atlas | 16 | ⏳ |
| Move to the NiiVue mono repo | The `niivue/niivue` repo says it will be archived on 15 Jan 2027 ([GitHub][niivue]) | 4 | ⏳ |

## Known issues

| Issue | Effect | Plan |
| --- | --- | --- |
| Tumour core is under-segmented on some cases | BRATS_004 and BRATS_005: TC Dice 0.64 and 0.66; the model finds about half the core volume | Look at the test-set results; train longer or tune |
| First 3D load is slow | Building the meshes takes 2–4 s per case and label type (then cached) | Build them right after each prediction |
| 3D surfaces are smoothed | Smoothing and the 15% cut-off change small details of the folds; it is a picture, not a measurement | Keep the measurements from voxels, not meshes (done) |
| Uploads block | The request waits for the model: 6.4 s on a MacBook Air with the Apple GPU, much longer on a CPU | Background jobs |
| Atlas labels are approximate | Tumours push the brain out of shape; affine registration only | Keep the "approximate" label; see [Anatomy atlas](06-anatomy-atlas.md) |
| Upload size checked after reading | A 300 MB+ file is read into memory before it is refused | Check `Content-Length` / stream to disk |
| Duplicate prediction code | `scripts/predict_case.py` has its own copy instead of importing `brain_atlas.inference` | Refactor |
| Clip plane cuts the far side (Volume look only) | In NiiVue's "Volume" look the slice plane cuts the side away from the default camera. The realistic look has front / top / side cuts | Pick the plane from the camera angle |
| Uploads are never deleted | `outputs/uploads/` grows | Delete after 24 h |

[niivue]: https://github.com/niivue/niivue
