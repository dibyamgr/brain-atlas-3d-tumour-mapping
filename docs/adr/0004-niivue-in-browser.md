# ADR 0004 · NiiVue in the browser instead of server-rendered images

**Status:** Accepted

**Context:** Users must rotate a 3D brain, slice it and switch overlays quickly. The server could render PNG slices, or the browser could draw the volume itself.

**Decision:** Send NIfTI files to the browser and draw them with [NiiVue](https://github.com/niivue/niivue) (WebGL).

**Consequences:**
- ✅ Smooth 3D rotation, slicing and opacity with no server work per frame.
- ✅ The server stays simple: it only serves files and JSON.
- ⚠️ Each volume is a few MB to download (cached on the server after the first cut).
- ⚠️ Needs a WebGL-capable browser. The `niivue/niivue` repo is moving to a new mono repo (see [Roadmap](../07-roadmap.md)).
