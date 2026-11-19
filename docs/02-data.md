# 02 · Data card: MSD Task01 Brain Tumour

> [!WARNING]
> Educational project. Not a medical device. Not for diagnosis.

## At a glance

| Item | Value | Source |
| --- | --- | --- |
| Name | Medical Segmentation Decathlon (MSD), Task01_BrainTumour | [Antonelli et al. 2022][msd] |
| Origin | The same cases as the BraTS 2016 and 2017 challenges | [Antonelli et al. 2022][msd] |
| Where | AWS Registry of Open Data, `s3://msd-for-monai/Task01_BrainTumour.tar` (region us-west-2) | [AWS registry][aws] |
| Size | 7.6 GB (7,608,266,240 bytes, one `.tar` file) | HTTP header of the file |
| Access | Public, no AWS account needed | [AWS registry][aws] |
| Licence | CC BY-SA 4.0 | [Antonelli et al. 2022][msd], `dataset.json`, [licence text][ccbysa4] |
| Cases | 750 in total: 484 with labels (training), 266 without labels (test) | [Antonelli et al. 2022][msd], `dataset.json` |
| MRI types | FLAIR, T1, T1gd (T1 with contrast), T2 | [Antonelli et al. 2022][msd] |

**Words:** **BraTS** = the Brain Tumor Segmentation challenge, a yearly contest for these algorithms ([Menze et al. 2015][menze]). **Voxel** = a 3D pixel. **NIfTI** (`.nii.gz`) = the standard file format for 3D brain scans ([NIfTI site][nifti]).

## How the data was made

From the BraTS papers ([Menze et al. 2015][menze], [Bakas et al. 2017][bakas]):

1. **Multi-institution:** scans come from many hospitals and scanners, with no single imaging protocol.
2. **Expert-annotated:** tumour regions were outlined (an automatic method, then corrected by an expert neuroradiologist in Bakas et al.).
3. **Co-registered:** all 4 MRI types of a patient were lined up to the same T1 anatomical template (SRI24) with affine registration.
4. **Resampled** to 1 mm³ voxels.
5. **Skull-stripped:** the skull was removed, so only the brain is left.

## Files and shapes

```
Task01_BrainTumour/
├── dataset.json          names of the channels and labels, list of cases
├── imagesTr/BRATS_001.nii.gz   one 4D scan: (240, 240, 155, 4)
├── labelsTr/BRATS_001.nii.gz   one label map: (240, 240, 155), values 0–3
└── imagesTs/…                  266 scans with no labels
```

Checked in [notebook 01](../notebooks/01_explore_scans.ipynb): shape `(240, 240, 155, 4)`, voxel size 1 × 1 × 1 mm, labels only 0–3, image and label grids aligned.

## Channels: what each MRI type shows

| Channel | MRI type | What stands out |
| --- | --- | --- |
| 0 | FLAIR | Swelling (edema) is bright |
| 1 | T1 | Normal anatomy |
| 2 | T1gd (T1 + gadolinium contrast) | The active tumour is bright, often a ring |
| 3 | T2 | Fluid and tumour are bright |

The FLAIR and T1gd notes come from [Bakas et al. 2017][bakas]. The T1 and T2 notes are general MRI knowledge, kept simple.

## Labels and regions

| Label | Meaning | How it looks (Bakas et al. 2017) |
| --- | --- | --- |
| 0 | Background (healthy brain or air) | |
| 1 | Edema (swelling around the tumour) | Bright on FLAIR |
| 2 | Non-enhancing tumour (includes dead tissue) | Dark on T1gd |
| 3 | Enhancing tumour (active, leaky blood vessels) | Bright on T1gd |

The model and the scores use 3 **nested regions** (each one contains the next):

| Region | Labels | Plain words |
| --- | --- | --- |
| WT, whole tumour | 1 + 2 + 3 | Everything abnormal |
| TC, tumour core | 2 + 3 | The tumour without the swelling |
| ET, enhancing tumour | 3 | The active part |

## How we store it

| Where | What | Why |
| --- | --- | --- |
| Kaggle (private dataset, versioned) | Full copy, all 750 cases | Training runs next to the data: move the work to the data |
| Laptop `data/raw/` | 5 sample cases, about 50 MB | Enough to run the apps |
| Git | Nothing | Too large, and licensed separately (see `.gitignore`) |

## The split: train / validation / test

- **70 / 15 / 15** of the 484 labelled cases, shuffled with **seed 42**: **338 / 72 / 74** patients.
- Saved once to `split.json` (on Kaggle). If the file exists, it is reused, so the test set never changes.
- **Patient-level:** one case = one patient, so splitting cases splits patients. No patient is in two groups.
- **Why:** if a patient were in both training and test, the model could "remember" them, and the test score would be too good to be true. This is called **leakage**.

Code: section 3 of [notebook 02](../notebooks/02_train_segresnet.ipynb). See also [ADR 0003](adr/0003-patient-level-split.md).

## Known issues

| Issue | What we do |
| --- | --- |
| macOS `._` files (hidden Mac metadata, for example `._BRATS_001.nii.gz`) | All code searches for `BRATS_*.nii.gz`, so `._` files are skipped |
| Class imbalance: tumour is only 0.7–2.0% of voxels in our 5 samples (notebook 01) | Dice loss and tumour-centred crops (see [Model card](03-model.md)) |
| Orientation: Bakas et al. stored scans in LPS; our files' headers say RAS | The code reads the header; left/right in the app follows it (see [Anatomy atlas](06-anatomy-atlas.md)) |
| Different scanners and hospitals | Each MRI type is normalised per scan (mean 0, std 1 inside the brain) |
| The 266 test scans have no labels | We test on our own 74 held-out patients instead |

## Further reading

- Antonelli M. et al. *The Medical Segmentation Decathlon.* Nature Communications 13, 4128 (2022). [doi][msd]
- Simpson A. L. et al. *A large annotated medical image dataset for the development and evaluation of segmentation algorithms.* arXiv 1902.09063 (2019). [arXiv][simpson]
- Menze B. H. et al. *The Multimodal Brain Tumor Image Segmentation Benchmark (BRATS).* IEEE TMI 34, 1993–2024 (2015). [doi][menze]
- Bakas S. et al. *Advancing The Cancer Genome Atlas glioma MRI collections with expert segmentation labels and radiomic features.* Scientific Data 4, 170117 (2017). [doi][bakas]
- Decathlon website: [medicaldecathlon.com][msdweb]

[msd]: https://doi.org/10.1038/s41467-022-30695-9
[simpson]: https://arxiv.org/abs/1902.09063
[menze]: https://doi.org/10.1109/TMI.2014.2377694
[bakas]: https://doi.org/10.1038/sdata.2017.117
[aws]: https://registry.opendata.aws/msd/
[msdweb]: http://medicaldecathlon.com/
[ccbysa4]: https://creativecommons.org/licenses/by-sa/4.0/
[nifti]: https://nifti.nimh.nih.gov/
