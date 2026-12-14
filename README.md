# Brain Atlas

**Explore brain tumours in 3D: real MRI scans, expert labels and a 3D deep learning model you can train yourself.**

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![three.js](https://img.shields.io/badge/three.js-r187-000000?logo=threedotjs&logoColor=white)
![MONAI](https://img.shields.io/badge/MONAI-1.6.2-6B46C1)
![Data licence](https://img.shields.io/badge/data-CC%20BY--SA%204.0-lightgrey)

![Brain Atlas web app: a realistic 3D brain cut open to show the tumour, with linked MRI slices and a measurements panel](docs/images/web_realistic_cut.png)

> [!WARNING]
> **Educational project. Not a medical device. Not for diagnosis or treatment.**
> It uses public, de-identified research data. Do not upload real patient scans.

## Features

- **Pick a case or upload your own** 4-channel MRI (`.nii.gz`).
- **4 MRI types:** FLAIR, T1, T1 + contrast (T1gd), T2.
- **4 views:** MRI only, expert labels, model prediction, and prediction vs experts (match / false alarm / missed).
- **Realistic 3D (three.js):** the brain's folded surface, lit like a real object. Rotate it, see the tumour through a glass brain, or cut it open from the front, top or side.
- **Interactive:** hover to name a lobe or tumour region; click a point in 3D and the slices jump to it. A second "Volume" look shows NiiVue's see-through scan render.
- **Look inside:** region toggles, label and brain opacity, and a slice-through plane for the 3D view.
- **Linked slices:** axial, coronal and sagittal views that follow your clicks.
- **Numbers:** volume in mL and Dice score (overlap with the experts) for each tumour region.
- **Brain lobes:** lobe colours on the slices, lobe names in 3D, and "where is the tumour" (approximate).
- **Desktop viewer:** a PyVista app with click-to-measure and a 360° GIF export.

## Quick start (Mac, Apple Silicon)

You need Python 3.14, Node.js 20.19 or newer, and about 1 GB of free disk space.

1. **Get the code and make a virtual environment** (a private folder of Python packages for this project):
   ```bash
   git clone https://github.com/dibyamgr/brain-atlas-3d-tumour-mapping.git brain-atlas && cd brain-atlas
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. **Download 5 sample scans.** This streams the whole 7.6 GB archive (no account needed) but only saves the files you name, about 50 MB:
   ```bash
   mkdir -p data/raw
   curl -L https://msd-for-monai.s3-us-west-2.amazonaws.com/Task01_BrainTumour.tar | tar -xf - -C data/raw \
     Task01_BrainTumour/dataset.json \
     Task01_BrainTumour/imagesTr/BRATS_00{1,2,3,4,5}.nii.gz \
     Task01_BrainTumour/labelsTr/BRATS_00{1,2,3,4,5}.nii.gz
   ```
3. **Get the trained model.** Train it with [notebooks/02_train_segresnet.ipynb](notebooks/02_train_segresnet.ipynb) on Kaggle, then save `best_model.pt` to `models/best_model.pt`.
4. **Build the lobe atlas.** Download `sri24_labels_nifti.zip` from the [SRI24 atlas page](https://www.nitrc.org/projects/sri24), then:
   ```bash
   unzip sri24_labels_nifti.zip -d data/atlas
   python scripts/build_lobe_atlas.py
   ```
   Check `outputs/atlas_check.png`: the colours should sit on the brain.
5. **Make predictions** for the sample scans:
   ```bash
   python scripts/predict_case.py BRATS_001 BRATS_002 BRATS_003 BRATS_004 BRATS_005
   ```
6. **Start the backend** (terminal 1):
   ```bash
   uvicorn web.backend.app:app --reload --port 8000
   ```
7. **Start the frontend** (terminal 2):
   ```bash
   cd web/frontend && npm install && npm run dev
   ```
8. **Open** http://127.0.0.1:5173.

Optional: the desktop viewer runs with `python viewer/brain_viewer.py BRATS_001`. Run the tests with `python -m pytest` (no data needed).

## Project structure

```
brain-atlas/
├── brain_atlas/      shared Python code: model inference, Dice, lobe breakdown, 3D meshes
├── notebooks/        01 explore the scans, 02 train the model (on Kaggle)
├── scripts/          inspect a scan, predict cases, build the lobe atlas
├── viewer/           PyVista desktop 3D viewer
├── web/backend/      FastAPI web API
├── web/frontend/     React + TypeScript + Vite + NiiVue + three.js web app
├── tests/            unit tests (no data needed): python -m pytest
├── docs/             the documentation, diagrams and screenshots
├── data/             scans and atlas (not in Git, you download them)
├── models/           trained model weights (not in Git)
└── outputs/          predictions, web cache, uploads (not in Git)
```

## How it works

1. **Data:** 484 brain MRI scans with expert tumour labels, from the Medical Segmentation Decathlon. Each scan has 4 MRI types.
2. **Training:** a 3D neural network (MONAI SegResNet) learns to draw the tumour. It trains on a free Kaggle GPU.
3. **Prediction:** the model looks at the scan in overlapping cubes and marks 3 regions: whole tumour, tumour core and enhancing tumour.
4. **API:** FastAPI serves scans, labels, predictions, scores and lobe data from files on your computer.
5. **Viewer:** the server turns the brain and tumour into 3D surface meshes; three.js lights them in your browser. NiiVue draws the linked slices. All drawing happens on your GPU (WebGL), not on the server.

```mermaid
flowchart LR
  subgraph Cloud["Training (CURRENT)"]
    S3[("AWS S3<br/>MSD dataset")] --> K["Kaggle GPU<br/>notebook 02"]
  end
  K -- "best_model.pt<br/>(manual download)" --> M
  subgraph Laptop["Your Mac (CURRENT)"]
    B["Browser<br/>React + NiiVue + three.js"] <-- "HTTP /api" --> A["FastAPI<br/>web/backend/app.py"]
    A --> D[("data/raw<br/>data/atlas")]
    A --> O[("outputs/")]
    A --> M[("models/<br/>best_model.pt")]
  end
  classDef fe fill:#dbeafe,stroke:#2563eb,color:#000
  classDef be fill:#dcfce7,stroke:#16a34a,color:#000
  classDef ml fill:#ede9fe,stroke:#7c3aed,color:#000
  classDef st fill:#ffedd5,stroke:#ea580c,color:#000
  class B fe
  class A be
  class K ml
  class S3,D,O,M st
```

Everything above runs today. There is no database and no cloud server yet. See [System design](docs/05-system-design.md) for the planned version.

## Results

Dice score = how much the model's tumour overlaps the experts' tumour (1.00 = perfect, 0 = none).

| Region | What it is | Test Dice (74 patients) |
| --- | --- | --- |
| WT | Whole tumour (labels 1 + 2 + 3) | Pending |
| TC | Tumour core (labels 2 + 3) | Pending |
| ET | Enhancing tumour (label 3) | Pending |

The test-set scores come from [notebook 03](notebooks/03_evaluate_test.ipynb), which scores the 74 held-out patients once.

**Sanity check on the 5 cases on this laptop** (model trained for about 10 hours on Kaggle). These are **not** test results: these 5 cases may be in the training set (the split file lives on Kaggle), so they can look better than the truth.

| Region | BRATS_001 | BRATS_002 | BRATS_003 | BRATS_004 | BRATS_005 | Mean |
| --- | --- | --- | --- | --- | --- | --- |
| WT | 0.88 | 0.90 | 0.91 | 0.94 | 0.80 | 0.88 |
| TC | 0.94 | 0.88 | 0.92 | 0.64 | 0.66 | 0.81 |
| ET | 0.85 | 0.87 | 0.92 | 0.82 | 0.66 | 0.82 |

From `python scripts/predict_case.py BRATS_001 ... BRATS_005` (scores saved in `outputs/predictions/`). The first quick model scored WT 0.14 on BRATS_001; this one scores 0.88.

## Documentation

| Doc | What is inside |
| --- | --- |
| [01 Overview](docs/01-overview.md) | What it does, who it is for, screenshots |
| [02 Data](docs/02-data.md) | Data card: source, licence, labels, split |
| [03 Model](docs/03-model.md) | Model card: architecture, training, evaluation, limits |
| [04 How it works](docs/04-how-it-works.md) | From scan to model to viewer, step by step |
| [05 System design](docs/05-system-design.md) | Architecture, API, current and planned |
| [06 Anatomy atlas](docs/06-anatomy-atlas.md) | How lobe labels work and why they are approximate |
| [07 Roadmap](docs/07-roadmap.md) | Future features and known issues |
| [08 Glossary](docs/08-glossary.md) | Every term, one line each |
| [Decision records](docs/adr/) | Why we chose what we chose |

## Data and atlas licences

| What | Licence | Cite |
| --- | --- | --- |
| Medical Segmentation Decathlon, Task01_BrainTumour ([AWS](https://registry.opendata.aws/msd/)) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Antonelli et al. 2022; Simpson et al. 2019 |
| BraTS 2016/2017 (the source of the MSD brain cases) | see MSD | Menze et al. 2015; Bakas et al. 2017 |
| SRI24 atlas with LPBA40 labels ([NITRC](https://www.nitrc.org/projects/sri24)) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | Rohlfing et al. 2010; Shattuck et al. 2008 |
| MONAI ([GitHub](https://github.com/Project-MONAI/MONAI)) | Apache-2.0 | |
| NiiVue ([GitHub](https://github.com/niivue/niivue)) | BSD-2-Clause | |

Data, model weights and atlas files are **not** stored in this repository. You download them yourself (see Quick start).

### Citations

- Antonelli M. et al. **The Medical Segmentation Decathlon.** *Nature Communications* 13, 4128 (2022). https://doi.org/10.1038/s41467-022-30695-9
- Simpson A. L. et al. **A large annotated medical image dataset for the development and evaluation of segmentation algorithms.** arXiv (2019). https://arxiv.org/abs/1902.09063
- Menze B. H. et al. **The Multimodal Brain Tumor Image Segmentation Benchmark (BRATS).** *IEEE Transactions on Medical Imaging* 34, 1993–2024 (2015). https://doi.org/10.1109/TMI.2014.2377694
- Bakas S. et al. **Advancing The Cancer Genome Atlas glioma MRI collections with expert segmentation labels and radiomic features.** *Scientific Data* 4, 170117 (2017). https://doi.org/10.1038/sdata.2017.117
- Myronenko A. **3D MRI brain tumor segmentation using autoencoder regularization.** arXiv (2018). https://arxiv.org/abs/1810.11654
- Rohlfing T. et al. **The SRI24 multichannel atlas of normal adult human brain structure.** *Human Brain Mapping* 31, 798–819 (2010). https://doi.org/10.1002/hbm.20906
- Shattuck D. W. et al. **Construction of a 3D probabilistic atlas of human cortical structures.** *NeuroImage* 39, 1064–1080 (2008). https://doi.org/10.1016/j.neuroimage.2007.09.031

## Disclaimer

This is an **educational research project**. It is **not a medical device** and it must **not** be used for diagnosis, treatment or any clinical decision. The model can be wrong, and the lobe labels are approximate. The data is public and de-identified. Please do not upload real patient scans.

## Licence of this code

No licence has been chosen yet, so all rights are reserved for now. The data and atlas keep their own licences above.
