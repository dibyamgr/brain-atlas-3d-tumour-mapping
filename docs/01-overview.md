# 01 · Overview

> [!WARNING]
> **Educational project. Not a medical device. Not for diagnosis or treatment.** Uses public, de-identified research data only.

## What it does

Brain Atlas loads a brain MRI scan, runs a 3D deep learning model on it, and lets you explore the tumour in 3D in your browser.

| You can… | How |
| --- | --- |
| Open a scan | Pick one of the sample cases, or upload your own 4-channel MRI (`.nii.gz`) |
| Switch the MRI type | FLAIR, T1, T1 + contrast (T1gd), T2 |
| Compare answers | MRI only · expert labels · model prediction · prediction vs experts |
| See it in 3D | A realistic brain surface (three.js): glass mode, cut open from front/top/side, hover for names, click to move the slices |
| Look inside | Region toggles, opacity sliders, a slice-through plane in 3D |
| Read the numbers | Volume (mL) and Dice score for each tumour region |
| See the anatomy | Lobe colours on slices, lobe names in 3D, "Where is the tumour?" (approximate) |

**Words used above** (full list in the [Glossary](08-glossary.md)):
- **MRI:** a scanner that uses magnets to take 3D pictures of soft tissue.
- **Segmentation:** colouring every voxel (3D pixel) by what it is, for example "tumour" or "not tumour".
- **Dice score:** how much two outlines overlap, from 0 (none) to 1 (perfect).

## Who it is for

| Audience | What they get |
| --- | --- |
| Students and learners | A hands-on way to see what brain tumour segmentation looks like |
| Recruiters and engineers | A full-stack ML project: data → training → API → 3D web app |
| The author | A portfolio project and a way to learn ML and medical imaging |

It is **not** for doctors, patients or any clinical use.

## Two apps, one model

| App | Tech | Start it |
| --- | --- | --- |
| Web app | FastAPI + React + NiiVue + three.js | See the [Quick start](../README.md#quick-start-mac-apple-silicon) |
| Desktop viewer | PyVista | `python viewer/brain_viewer.py BRATS_001` |

Both use the same prediction code in [`brain_atlas/inference.py`](../brain_atlas/inference.py).

## Screenshots

| Screen | File |
| --- | --- |
| Realistic 3D, cut open from the front | ![Realistic 3D view cut open](images/web_realistic_cut.png) |
| Glass brain with lobe labels | ![Glass brain with lobe labels](images/web_lobe_labels.png) |
| Prediction vs experts (green match, red false alarm, blue missed) | ![Prediction vs experts](images/web_prediction_vs_experts.png) |
| "Volume" look (NiiVue) | ![NiiVue volume view](images/web_volume_view.png) |

## Current status

| Part | Status |
| --- | --- |
| Data exploration, training notebook | CURRENT: done |
| Web app and desktop viewer | CURRENT: working on 5 sample cases |
| Model quality | CURRENT: model trained about 10 h; mean WT Dice 0.88 on the 5 local cases (not a test result); test-set Dice pending ([notebook 03](../notebooks/03_evaluate_test.ipynb)) |
| Database, cloud hosting | PLANNED: see [System design](05-system-design.md) |

## Cost

Under $100 CAD total. Today it costs **$0**: training runs on a free Kaggle GPU and everything else runs on a MacBook Air (Apple Silicon).
