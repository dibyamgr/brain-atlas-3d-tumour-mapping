# ADR 0003 · Patient-level 70/15/15 split

**Status:** Accepted

**Context:** We need data to learn from (train), to pick the best model (validation) and to give one final honest score (test). If a patient's scan were in two groups, the score would be too good (leakage).

**Decision:** Shuffle the 484 labelled cases with seed 42 and split 70/15/15 → 338 / 72 / 74. One case = one patient. Save it once to `split.json` and reuse it on every run.

**Consequences:**
- ✅ No patient is in two groups; the code asserts this.
- ✅ Reproducible: the same seed and file give the same split.
- ⚠️ 74 test patients is a small test set, so scores have some noise.
- ⚠️ `split.json` lives on Kaggle; it must be kept with the model.
