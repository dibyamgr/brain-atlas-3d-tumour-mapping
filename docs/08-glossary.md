# 08 · Glossary

One line each, A to Z.

| Term | Meaning |
| --- | --- |
| Adam | An optimiser: the rule that nudges the model's numbers after each example |
| ADR | Architecture Decision Record: a short note on one decision and why it was made |
| Affine registration | Lining up two scans by moving, turning, stretching and shearing only (no bending) |
| Agreement view | Colours where the model and the experts agree (green), and disagree (red = false alarm, blue = missed) |
| Atlas | A map of a normal brain with every area named |
| Augmentation | Small random changes (flips, brightness) so the model can't memorise exact scans |
| Axial / coronal / sagittal | The 3 slice directions: from above, from the front, from the side |
| BraTS | Brain Tumor Segmentation challenge: a yearly contest with expert-labelled brain tumour MRIs |
| CC BY-SA | Creative Commons licence: share and adapt, but credit the source and use the same licence |
| CDN | Content Delivery Network: servers around the world that serve static files fast |
| Checkpoint | A saved copy of the model during training, so you can resume |
| Class imbalance | One class (background) is much bigger than another (tumour, ~1–2% of voxels) |
| CNN | Convolutional Neural Network: learns patterns by sliding small filters over an image |
| Co-registered | All MRI types of a patient lined up so voxel (x, y, z) is the same spot |
| CORS | Browser rule that blocks calls to another domain unless the server allows it |
| Cosine schedule | Learning steps start big and shrink smoothly, like a cosine curve |
| Crop | Cutting a smaller cube out of the scan |
| Dice loss | 1 − Dice; training pushes it down, which pushes overlap up |
| Dice score | Overlap of two outlines: 2 × overlap ÷ (size A + size B); 1 = perfect, 0 = none |
| DICOM | The file format hospitals use for medical images |
| Edema (ED) | Swelling around the tumour; label 1; bright on FLAIR |
| Encoder-decoder | Network shape: shrink to understand *what*, grow back to say *where* |
| Enhancing tumour (ET) | The active tumour; label 3; bright on T1gd |
| Epoch | The model has seen every training patient once |
| FastAPI | A Python framework for web APIs |
| FLAIR | MRI type where fluid is dark and swelling is bright |
| Fresnel effect | Surfaces seen edge-on look more solid than surfaces facing you; used for the glass brain |
| Gadolinium (Gd) | A contrast dye; leaks into active tumour and makes it bright on T1 |
| GPU | Graphics chip; trains neural networks much faster than a CPU |
| Gyrus / sulcus | A fold on the brain's surface / the groove between two folds |
| Hemisphere | Left or right half of the brain |
| Inference | Using a trained model to make a prediction |
| Kaggle | A website with free GPU notebooks and datasets |
| Label map | A 3D grid where each voxel holds a number for what it is (0–3 here) |
| Leakage | When test data sneaks into training, so the score looks better than it is |
| Lobe | A large region of the brain: frontal, parietal, temporal, occipital |
| LPBA40 | An atlas with 56 brain structures outlined in 40 healthy people |
| Marching cubes | An algorithm that turns a 3D mask into a surface made of small triangles |
| Mass effect | A tumour pushing the brain around it out of shape |
| Mesh | A 3D surface made of triangles, the way 3D graphics draw shapes |
| MONAI | A PyTorch toolkit for medical imaging |
| MPS | Metal Performance Shaders: PyTorch's way to use the Apple GPU |
| MRI | Magnetic Resonance Imaging: 3D pictures of soft tissue using magnets |
| MSD | Medical Segmentation Decathlon: 10 public medical segmentation datasets |
| NIfTI (`.nii.gz`) | The standard file format for 3D brain scans |
| NiiVue | A WebGL viewer that draws NIfTI scans in the browser |
| Non-enhancing tumour (NET) | Tumour core that does not take up dye, including dead tissue; label 2 |
| Normalise | Rescale values to mean 0 and standard deviation 1 |
| Overfitting | The model memorises training data and does worse on new data |
| Patient-level split | Every patient is in exactly one group: train, validation or test |
| PHI | Protected Health Information: data that can identify a patient |
| PyVista | A Python library for 3D visualisation (used by the desktop viewer) |
| RAS / LPS | Axis directions: Right-Anterior-Superior or Left-Posterior-Superior |
| Registration | Lining up one image with another |
| Segmentation | Colouring every voxel by what it is |
| SegResNet | A 3D encoder-decoder CNN for segmentation, from MONAI |
| Sigmoid | Squashes any number into 0–1, a probability |
| Signed URL | A temporary link that lets someone read or write one file in storage |
| Skull-stripped | The skull is removed from the scan; only the brain is left |
| Sliding window | Predicting a big scan cube by cube, with overlap, then stitching |
| SRI24 | A normal adult brain template built from 24 people |
| T1 / T1gd / T2 | MRI types: T1 shows anatomy; T1gd is T1 with contrast dye; T2 shows fluid bright |
| Taubin smoothing | Smoothing a mesh by moving points toward their neighbours and back, so it does not shrink |
| Test set | Patients held back until the very end for one honest score |
| three.js | A JavaScript library for 3D graphics in the browser, built on WebGL |
| Tone mapping | Turning very bright 3D lighting into colours a screen can show, like a camera's exposure |
| Tumour core (TC) | Labels 2 + 3: the tumour without the swelling |
| Validation set | Patients used during training to pick the best model; never trained on |
| Voxel | A 3D pixel; 1 × 1 × 1 mm here |
| WebGL | Lets the browser use the graphics chip for 3D |
| Whole tumour (WT) | Labels 1 + 2 + 3: everything abnormal |
