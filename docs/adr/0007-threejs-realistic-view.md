# ADR 0007 · three.js surfaces for a realistic 3D view, next to NiiVue

**Status:** Accepted

**Context:** NiiVue's volume render is accurate but looks like a grey, see-through cloud. For a portfolio demo the 3D view should look like a real brain and feel interactive (hover, click, cut open).

**Decision:** The backend turns the brain and tumour into surface meshes ([`brain_atlas/meshes.py`](../../brain_atlas/meshes.py)); [three.js](https://threejs.org/docs/) lights them in the browser. NiiVue stays for the slices and as a second "Volume" look.

**Consequences:**
- ✅ Real folds, studio lighting, glass mode, cut-away views, hover names and click-to-jump slices.
- ✅ Meshes are built once (2–4 s) and cached; the browser only draws.
- ⚠️ Two 3D libraries to keep up to date; the first load of each case is slower.
- ⚠️ Meshes are smoothed pictures. All numbers (mL, Dice) still come from voxels.
