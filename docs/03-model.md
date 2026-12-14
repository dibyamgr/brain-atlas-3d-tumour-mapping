# 03 · Model card: SegResNet brain tumour segmentation

> [!WARNING]
> Educational project. Not a medical device. Not for diagnosis. The model can be wrong.

## What the model is, in plain words

**SegResNet** is a 3D **convolutional neural network** (CNN: a network that learns patterns by sliding small filters over an image). It has an **encoder-decoder** shape:

- The **encoder** shrinks the scan step by step to understand *what* is there.
- The **decoder** grows it back to full size to say *where* it is, voxel by voxel.

It comes from Myronenko's BraTS 2018 winning method ([Myronenko 2018][myro]). MONAI's version leaves out that paper's extra "autoencoder" branch ([MONAI source][segsrc]).

| | |
| --- | --- |
| Library | [MONAI][monai] 1.6.2 (a PyTorch toolkit for medical images) |
| Settings | `blocks_down=[1,2,2,4]`, `blocks_up=[1,1,1]`, `init_filters=16`, `dropout_prob=0.2` |
| Size | 4.7 million learnable numbers (parameters); file `best_model.pt` is 18 MB |
| Input | 4 channels (FLAIR, T1, T1gd, T2), each normalised to mean 0, std 1 inside the brain |
| Output | 3 channels: TC, WT, ET. Each goes through a **sigmoid** (squashes a number into 0–1, a probability) |
| Why 3 separate yes/no outputs | The regions overlap (ET is inside TC, TC is inside WT), so each one is its own question |

## Training recipe

Code: [notebook 02](../notebooks/02_train_segresnet.ipynb), run on a Kaggle GPU.

| Setting | Value | Why |
| --- | --- | --- |
| Split | 338 / 72 / 74 patients (70/15/15, seed 42) | No leakage; see [ADR 0003](adr/0003-patient-level-split.md) |
| Input crops | 128 × 128 × 128 voxels, 2 per scan per epoch | A whole scan does not fit in GPU memory |
| Crop centre | Half on tumour, half random (`RandCropByPosNegLabeld`) | Tumour is only ~1–2% of voxels, so the model must see enough of it |
| Augmentation | Random flips on 3 axes, small brightness scale and shift | The model cannot memorise exact scans |
| Loss | Dice loss (1 − Dice), with sigmoid | Not fooled by the ~98% background, unlike accuracy |
| Optimiser | Adam, learning rate 1e-4, weight decay 1e-5 | A standard, stable choice |
| Schedule | Cosine: big steps first, smaller near the end | Settles gently into a good solution |
| Epochs | 50 (an epoch = every training patient seen once) | Fits in one Kaggle session of about 10 h |
| Mixed precision | On (CUDA) | Faster, less GPU memory |
| Validation | Every 2 epochs, whole scans, sliding window | Measures real use, not crops |
| Checkpoints | `last_checkpoint.pt` every epoch; `best_model.pt` when validation Dice improves | Kaggle sessions have a time limit; the notebook stops itself at 10.5 h and can resume |
| Quick run | `QUICK_RUN = True`: 16 patients, 2 epochs | Checks the code works in minutes |

**Training time:** about 10 hours on a Kaggle GPU (one session; the notebook stops itself at 10.5 h). **Best validation Dice:** not stored in the model file; it is printed in the training notebook's log on Kaggle. The saved `best_model.pt` holds only the weights (4.7 million numbers, 18 MB), not the training log.

## How a prediction is made

Code: [`brain_atlas/inference.py`](../brain_atlas/inference.py).

1. Normalise each MRI type (same as training).
2. **Sliding window:** look at overlapping 96³ cubes (50% overlap) and stitch the answers together.
3. Sigmoid, then **> 0.5** = yes for each region.
4. **Brain mask:** remove any "tumour" in the air outside the head.
5. Turn TC / WT / ET back into one label map: WT → 1, TC → 2, ET → 3, painted from the outside in.

On a MacBook Air (Apple GPU), one prediction took **6.1 s** (measured once on BRATS_002).

## Evaluation

**Metric: Dice** = 2 × overlap ÷ (size of prediction + size of truth). 1 = perfect, 0 = no overlap ([Dice 1945][dice]). If both are empty, we count it as 1.

**Test set:** the 74 held-out patients, scored once at the end with [notebook 03](../notebooks/03_evaluate_test.ipynb).

| Region | Test Dice (74 patients) |
| --- | --- |
| WT | Pending |
| TC | Pending |
| ET | Pending |
| Mean | Pending |

**Sanity check on the 5 cases on the laptop** (not the test set):

| Case | WT Dice | TC Dice | ET Dice | WT mL (model / experts) |
| --- | --- | --- | --- | --- |
| BRATS_001 | 0.88 | 0.94 | 0.85 | 132.2 / 111.7 |
| BRATS_002 | 0.90 | 0.88 | 0.87 | 74.0 / 63.1 |
| BRATS_003 | 0.91 | 0.92 | 0.92 | 165.1 / 173.9 |
| BRATS_004 | 0.94 | 0.64 | 0.82 | 110.9 / 120.7 |
| BRATS_005 | 0.80 | 0.66 | 0.66 | 63.3 / 80.7 |
| **Mean** | **0.88** | **0.81** | **0.82** | |

From `outputs/predictions/*_scores.json`, made with `python scripts/predict_case.py BRATS_001 BRATS_002 BRATS_003 BRATS_004 BRATS_005` on an Apple GPU.

> [!CAUTION]
> These 5 cases were picked by file name, not by the split. With 70% of patients in training, some of them were probably seen during training (`split.json` is on Kaggle, so we can't check here). Treat these numbers as "the model works", not as its real accuracy. The honest number is the test-set Dice above.

What the table shows: the whole tumour is found well. The core (TC) is harder: on BRATS_004 and BRATS_005 the model finds only about half of the experts' core volume (41.8 of 75.5 mL; 25.8 of 45.3 mL).

The first, quick model (2 epochs) marked most of the brain as tumour: WT Dice 0.14 on BRATS_001. It is kept as `models/quick_model_v0.pt` for comparison.

## Intended use

- ✅ Learning how 3D medical segmentation works.
- ✅ A portfolio demo on public, de-identified research data.
- ❌ Diagnosis, treatment planning, surgery, or any clinical decision.
- ❌ Real patient scans, or scans that are not skull-stripped, 1 mm, and lined up to SRI24 like BraTS.

## Limitations

- Trained only on BraTS-style glioma scans. Other tumours, other scanners or other preprocessing may fail silently.
- Needs all 4 MRI types, in the order FLAIR, T1, T1gd, T2.
- No confidence or uncertainty is shown yet (planned).
- It under-segments the tumour core on some cases (see the sanity check).
- Test-set results are still pending.

## Ethical notes

- The data is public and de-identified. Uploads stay on the computer that runs the backend.
- The labels come from experts, but experts also disagree with each other: BraTS reported Dice between raters of 74–85% ([Menze et al. 2015][menze]).
- A wrong but confident-looking 3D picture can mislead. Every screen says "Not for diagnosis".
- The data comes from a limited set of hospitals, so it may not represent every population.

[myro]: https://arxiv.org/abs/1810.11654
[segsrc]: https://github.com/Project-MONAI/MONAI/blob/dev/monai/networks/nets/segresnet.py
[monai]: https://github.com/Project-MONAI/MONAI
[dice]: https://doi.org/10.2307/1932409
[menze]: https://doi.org/10.1109/TMI.2014.2377694
