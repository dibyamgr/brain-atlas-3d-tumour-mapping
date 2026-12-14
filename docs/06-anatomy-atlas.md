# 06 · Anatomy atlas: how lobe labels work

> [!WARNING]
> Educational project. Not for diagnosis. **Lobe labels are approximate.**

## The idea in one sentence

An **atlas** is a map of a normal brain with every area named. Our scans were lined up to the same template as the atlas, so we can look up "which lobe is at this voxel?".

## The atlas we use

| Part | What it is | Source |
| --- | --- | --- |
| SRI24 | A template of the normal adult brain, built from 24 people | [Rohlfing et al. 2010][sri24], [NITRC page][nitrc] |
| LPBA40 labels | 56 brain structures outlined by hand in 40 healthy volunteers | [Shattuck et al. 2008][lpba40] |
| Licence | CC BY-SA 3.0 | `data/atlas/sri24/LICENSE`, [licence text][ccbysa3] |

The BraTS scans in our dataset were registered (lined up) to SRI24 ([Bakas et al. 2017][bakas]), and the atlas comes on the same 240 × 240 × 155 grid.

## How the lobe map is built

Script: [`scripts/build_lobe_atlas.py`](../scripts/build_lobe_atlas.py). Output: `data/atlas/lobes.nii.gz` + `data/atlas/lobes.json`.

1. **Read the 56 area names** from `LPBA40-labels.txt` (for example `"L_superior_frontal_gyrus"`).
2. **Group them into lobes** with keywords, first match wins (`lobe_for()`):

   | Lobe | Keywords |
   | --- | --- |
   | Frontal | frontal, precentral, rectus |
   | Parietal | postcentral, parietal, supramarginal, angular, precuneus |
   | Temporal | temporal, fusiform, parahippocampal, hippocampus |
   | Occipital | occipital, cuneus, lingual |
   | Insula · Cingulate · Deep grey matter | insula · cingulate · caudate, putamen, thalamus, pallidum |
   | Cerebellum · Brainstem | midline, no side |

   `L_` / `R_` gives the side. Result: **56 areas → 16 lobes** (7 per side + cerebellum + brainstem).
3. **Line it up** with a scan: put the atlas in RAS orientation, then try mirroring each axis and keep the one that overlaps the scan's brain best.
4. **Fill gaps:** voxels up to 8 mm from a labelled area take the nearest lobe (LPBA40 leaves white matter unnamed).
5. **Pin points:** for each lobe, a point on its outer surface, used for the 3D labels.
6. **Check picture:** `outputs/atlas_check.png` shows lobe colours on the scan.

### Alignment check (measured)

Overlap (Dice) between the lobe map and each scan's brain:

| BRATS_001 | BRATS_002 | BRATS_003 | BRATS_004 | BRATS_005 |
| --- | --- | --- | --- | --- |
| 0.81 | 0.86 | 0.88 | 0.75 | 0.84 |

## How the app uses it

| Feature | How |
| --- | --- |
| Lobe colours | The lobe map is drawn on the 2D slices, under the tumour |
| 3D lobe names | Lobes holding ≥ 5% of the tumour get a label at their pin point |
| 3D lobe colours | In the realistic 3D view, each point of the brain surface takes the colour of the nearest lobe; hover to read its name |
| "Where is the tumour?" | % of tumour voxels in each lobe (`lobe_breakdown()` in [`brain_atlas/atlas.py`](../brain_atlas/atlas.py)) |
| Which tumour? | The experts' outline if there is one, otherwise the model's |

Example (BRATS_001, experts' outline): right temporal lobe 50%, right insula 13%, right deep grey matter 11%, right frontal lobe 11%, right parietal lobe 7%, outside the atlas 6%.

## Why it is approximate

| Reason | Effect |
| --- | --- |
| Tumours push the brain out of shape (mass effect) | A lobe in the atlas may not be where it is in this patient |
| Registration to SRI24 is affine (stretch and turn only), not a full warp | Small areas and edges can be off by several mm |
| One template for everyone | Real brains differ in size and shape |
| LPBA40 does not name white matter | We fill gaps up to 8 mm; deeper tumour is "Outside the atlas" |
| Lobe borders are drawn by convention | Different atlases draw them differently |
| Left/right comes from the file header (RAS) | Bakas et al. stored scans in LPS; if a header were wrong, sides would swap. Our check found no flip needed, and lobes agree with the hemisphere result |

So the app always says **"approximate"**. It is a learning aid, not a surgical map.

[sri24]: https://doi.org/10.1002/hbm.20906
[lpba40]: https://doi.org/10.1016/j.neuroimage.2007.09.031
[nitrc]: https://www.nitrc.org/projects/sri24
[bakas]: https://doi.org/10.1038/sdata.2017.117
[ccbysa3]: https://creativecommons.org/licenses/by-sa/3.0/
