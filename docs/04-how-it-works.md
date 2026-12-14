# 04 · How it works: from scan to model to viewer

> [!WARNING]
> Educational project. Not a medical device. Not for diagnosis.

This page follows one scan through the whole system. Everything here is **CURRENT** (it runs today).

## The big picture

```mermaid
flowchart LR
  A["1 · Download<br/>MSD dataset"] --> B["2 · Check<br/>the data"]
  B --> C["3 · Split<br/>patients"]
  C --> D["4 · Train<br/>on Kaggle"]
  D --> E["5 · Model file<br/>best_model.pt"]
  E --> F["6 · Predict<br/>one scan"]
  F --> G["7 · Serve<br/>FastAPI"]
  G --> H["8 · View<br/>NiiVue / PyVista"]
  classDef ml fill:#ede9fe,stroke:#7c3aed,color:#000
  classDef st fill:#ffedd5,stroke:#ea580c,color:#000
  classDef be fill:#dcfce7,stroke:#16a34a,color:#000
  classDef fe fill:#dbeafe,stroke:#2563eb,color:#000
  class A,E st
  class B,C,D,F ml
  class G be
  class H fe
```

Detailed diagram: [`diagrams/ml-pipeline.drawio`](diagrams/ml-pipeline.drawio).

## Step by step

| # | Step | What happens | Code |
| --- | --- | --- | --- |
| 1 | Download | The 7.6 GB archive goes to Kaggle (full copy) and 5 cases go to the laptop | [README Quick start](../README.md#quick-start-mac-apple-silicon) |
| 2 | Check | Shapes, voxel size, label values 0–3, image and label aligned. "Is label 3 really the brightest on T1gd?" | [notebook 01](../notebooks/01_explore_scans.ipynb), [notebook 02 §2](../notebooks/02_train_segresnet.ipynb) |
| 3 | Split | 338 / 72 / 74 patients, seed 42, saved in `split.json` | [notebook 02 §3](../notebooks/02_train_segresnet.ipynb) |
| 4 | Train | 128³ crops, augmentation, SegResNet, Dice loss, Adam, cosine schedule | [notebook 02 §4–6](../notebooks/02_train_segresnet.ipynb) |
| 5 | Model file | The best model by validation Dice is saved, downloaded, put in `models/` | |
| 6 | Predict | Sliding window, sigmoid > 0.5, brain mask, label map 0–3 | [`brain_atlas/inference.py`](../brain_atlas/inference.py), [`scripts/predict_case.py`](../scripts/predict_case.py) |
| 7 | Serve | The API sends volumes, scores and lobe data as files and JSON | [`web/backend/app.py`](../web/backend/app.py) |
| 8 | Mesh | The brain and tumour masks become 3D surfaces: marching cubes, Taubin smoothing, groove depth for shading. Cached after the first build (2–4 s) | [`brain_atlas/meshes.py`](../brain_atlas/meshes.py) |
| 9 | View | three.js lights the surfaces in 3D; NiiVue draws the linked slices (and the optional "Volume" look) | [`web/frontend/src/Brain3D.tsx`](../web/frontend/src/Brain3D.tsx), [`web/frontend/src/Viewer.tsx`](../web/frontend/src/Viewer.tsx) |

## How the realistic 3D view is made

| Step | What we do | Why |
| --- | --- | --- |
| Brain surface | Keep brain voxels brighter than the darkest 15% on T1, so the fluid in the grooves is left out | The folds (gyri) and grooves (sulci) appear |
| Smooth field | Build the surface from the T1 brightness itself, blurred a little more head-to-foot | Removes "staircase" steps from the voxel grid and the stretched thick slices |
| Marching cubes | Place triangles where the field crosses the cut-off ([scikit-image][mc]) | Turns voxels into a surface |
| Taubin smoothing | Nudge each point toward its neighbours, then back a little | Smooth skin without shrinking the brain |
| Groove depth | Measure how deep each point sits below a "shrink-wrap" of the brain | The viewer darkens deep points, like shadows in real grooves |
| Tumour shells | Whole tumour ⊃ tumour core ⊃ enhancing tumour, as nested see-through shells | You see every region at once |
| Lighting | Studio reflections, a warm key light and a cool rim light, film-style tone mapping ([three.js][three]) | Looks like a real object, not a flat diagram |
| Glass mode | Surfaces facing you fade, edges stay solid (Fresnel effect); a depth pre-pass blends only the nearest fold | The tumour shows through without a muddy look |

The shapes are a picture of the MRI, not a medical model: smoothing changes small details.

[mc]: https://scikit-image.org/docs/stable/api/skimage.measure.html#skimage.measure.marching_cubes
[three]: https://threejs.org/docs/

## Inside one prediction

```
scan (240, 240, 155, 4)
  │  move channels first, normalise each MRI type inside the brain
  ▼
(4, 240, 240, 155)
  │  sliding window: 96³ cubes, 50% overlap, stitched together
  ▼
3 raw score maps: TC, WT, ET
  │  sigmoid → probability 0..1, then > 0.5 → yes/no
  │  brain mask: no tumour in the air outside the head
  ▼
label map (240, 240, 155): 0 background, 1 edema, 2 core, 3 enhancing
```

## What happens when you open a case in the web app

1. The browser asks `GET /api/cases` for the list.
2. It asks `GET /api/cases/BRATS_001/summary` for volumes, Dice, hemisphere and lobes.
3. NiiVue loads `GET /api/cases/BRATS_001/volumes/flair.nii.gz`. The API cuts one channel out of the 4D file once and caches it in `outputs/web_cache/`.
4. If a label view is on, NiiVue also loads `reference`, `prediction` or `agreement`.
5. If lobes are on, it loads `GET /api/atlas/lobes.nii.gz` for the slices and adds the lobe names in 3D.

Sequence diagrams: [`diagrams/request-flow.drawio`](diagrams/request-flow.drawio) and [System design](05-system-design.md#request-flows).

## What happens when you upload a scan

1. `POST /api/upload` with a `.nii` or `.nii.gz` file, at most 300 MB.
2. The API checks the shape is `(x, y, z, 4)`, saves it, runs the model, saves the prediction.
3. The request **waits** until the model is done. That took **6.4 s** on a MacBook Air with the Apple GPU (measured once). It would be much slower on a CPU.
4. The new case id (for example `upload_3f9a…`) comes back and the browser opens it. Uploads have no expert labels, so only the prediction is shown.

## The "agreement" view

For the whole tumour, each voxel gets one of 3 colours:

| Colour | Meaning | Rule |
| --- | --- | --- |
| Green | Match | Model yes, experts yes |
| Red | False alarm | Model yes, experts no |
| Blue | Missed | Model no, experts yes |

## Where the numbers come from

| Number | How |
| --- | --- |
| Volume (mL) | Count voxels × voxel size (1 mm³) ÷ 1000 |
| Dice | 2 × overlap ÷ (prediction + truth) |
| Hemisphere | Is the tumour centre right or left of the brain centre? (+x = patient's right) |
| Lobes | Share of tumour voxels in each lobe of the atlas (see [Anatomy atlas](06-anatomy-atlas.md)) |
