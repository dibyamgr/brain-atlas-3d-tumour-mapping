# ADR 0002 · Train our own model instead of the MONAI pretrained bundle

**Status:** Accepted

**Context:** MONAI offers ready-made pretrained models in its [Model Zoo](https://github.com/Project-MONAI/model-zoo), including brain tumour ones. We don't control which patients those models saw in training. If any of our 74 test patients were in their training data, our test score would be inflated: that is **leakage** (test data sneaking into training).

**Decision:** Train SegResNet ourselves on our own 338 training patients, with a fixed, saved split ([ADR 0003](0003-patient-level-split.md)).

**Consequences:**
- ✅ An honest test score: we know the model never saw the test patients.
- ✅ We learn the whole pipeline, which is the point of the project.
- ⚠️ More work, and our model may score lower than a pretrained one.
