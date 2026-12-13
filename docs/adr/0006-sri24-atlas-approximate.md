# ADR 0006 · The SRI24 atlas for lobe labels, labelled approximate

**Status:** Accepted

**Context:** Users want to know *where* a tumour is in plain words ("right temporal lobe"). The BraTS scans were registered to the SRI24 template, and SRI24 comes with LPBA40 labels (56 structures) on the same grid.

**Decision:** Group the LPBA40 structures into 16 lobes with [`scripts/build_lobe_atlas.py`](../../scripts/build_lobe_atlas.py) and look up tumour voxels in that map. Label every answer "approximate".

**Consequences:**
- ✅ No extra registration step and no extra model; works for every BraTS case.
- ⚠️ Tumours push the brain out of shape, and the registration is affine only, so borders can be off.
- ⚠️ Uploads that are not in SRI24 space will get wrong lobes (registration is on the roadmap).
- ⚠️ The atlas is CC BY-SA 3.0 and is not stored in Git.
