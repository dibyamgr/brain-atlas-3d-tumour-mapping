# ADR 0001 · Train on Kaggle, not the laptop

**Status:** Accepted

**Context:** Training a 3D network on 338 patients needs a CUDA GPU (NVIDIA graphics chip) for hours. The MacBook Air has no CUDA GPU, and the full dataset is 7.6 GB. The budget is under $100 CAD.

**Decision:** Train with [notebook 02](../../notebooks/02_train_segresnet.ipynb) on a free Kaggle GPU, next to a full copy of the data. Download only `best_model.pt` (18 MB) to the laptop.

**Consequences:**
- ✅ $0 training cost; the laptop keeps only ~50 MB of sample data ("move the work to the data").
- ⚠️ Kaggle sessions have a time limit, so the notebook saves a checkpoint every epoch, stops at 10.5 h and can resume.
- ⚠️ A manual step: download the model file and put it in `models/`.
