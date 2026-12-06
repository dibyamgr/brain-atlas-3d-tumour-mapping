# ADR 0005 · File system now, Postgres + object storage later

**Status:** Accepted (for now)

**Context:** Today there is one user, one machine and about 5 cases. The NIfTI files are the data. A database would only hold file paths.

**Decision:** CURRENT: store everything as files in `data/`, `outputs/` and `models/`. PLANNED: when the app is deployed, move files to object storage (S3 or R2) and metadata to Postgres (see [System design](../05-system-design.md#planned-database)).

**Consequences:**
- ✅ Nothing to install or run; easy to learn and debug.
- ⚠️ No history, no multi-user support, no job queue; uploads block.
- ⚠️ The case id regex and folder layout are the "schema" today; the migration must keep the same ids.
