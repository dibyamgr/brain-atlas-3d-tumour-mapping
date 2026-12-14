# 05 · System design (current + planned)

> [!WARNING]
> Educational project. Not a medical device. Not for diagnosis. No real patient data.

**Colour key for all diagrams:** 🟦 blue = frontend · 🟩 green = backend · 🟪 purple = ML · 🟧 orange = storage · grey dashed border = **PLANNED**.

---

## Part 1 · CURRENT (runs today)

Today there is **no database and no cloud server**. Everything runs on one laptop. Training runs on Kaggle.

```mermaid
flowchart LR
  subgraph Cloud["Training (CURRENT)"]
    S3[("AWS S3<br/>MSD dataset 7.6 GB")] --> K["Kaggle GPU<br/>notebook 02"]
  end
  K -- "best_model.pt<br/>(manual download)" --> M
  subgraph Laptop["MacBook Air (CURRENT)"]
    B["Browser<br/>React + NiiVue + three.js<br/>:5173"] <-- "/api via Vite proxy" --> A["FastAPI<br/>uvicorn :8000"]
    A --> D[("data/raw<br/>data/atlas")]
    A --> O[("outputs/<br/>predictions, web_cache, uploads")]
    A --> M[("models/best_model.pt")]
  end
  classDef fe fill:#dbeafe,stroke:#2563eb,color:#000
  classDef be fill:#dcfce7,stroke:#16a34a,color:#000
  classDef ml fill:#ede9fe,stroke:#7c3aed,color:#000
  classDef st fill:#ffedd5,stroke:#ea580c,color:#000
  class B fe
  class A be
  class K ml
  class S3,D,O,M st
```

Source: [`diagrams/architecture-current.drawio`](diagrams/architecture-current.drawio).

### Components

| Component | Tech | Where | Job |
| --- | --- | --- | --- |
| Frontend | React 19, TypeScript, Vite 7, NiiVue 0.69, three.js r187 | `web/frontend/` | UI; three.js draws the realistic 3D surfaces, NiiVue the slices and volume render (WebGL) |
| Backend | FastAPI, uvicorn | `web/backend/app.py` | Serves volumes, scores, atlas; runs uploads |
| Inference | PyTorch, MONAI | `brain_atlas/inference.py` | Same prediction code for API and CLI |
| Meshes | scikit-image, SciPy | `brain_atlas/meshes.py` | Brain and tumour surfaces for the 3D view |
| Atlas | NumPy, nibabel | `brain_atlas/atlas.py`, `scripts/build_lobe_atlas.py` | Lobe map and "where is the tumour" |
| Desktop viewer | PyVista | `viewer/brain_viewer.py` | Offline 3D viewer |
| Training | Kaggle notebook, GPU | `notebooks/02_train_segresnet.ipynb` | Produces `best_model.pt` |
| Storage | Local file system | `data/`, `outputs/`, `models/` | All files; nothing in Git |

The Vite dev server proxies `/api` to port 8000, so the browser talks to one origin and **no CORS setup is needed** today.

### API reference (from `web/backend/app.py`)

Interactive docs: http://127.0.0.1:8000/docs (FastAPI makes them automatically).

| Method | Path | Purpose | Errors |
| --- | --- | --- | --- |
| GET | `/api/health` | `{status, model_available}` | |
| GET | `/api/cases` | All dataset cases on disk + uploads, with `has_reference`, `has_prediction` | |
| GET | `/api/cases/{case_id}/summary` | Shape, voxel size, volumes + Dice per region, hemisphere, lobe shares | 400 bad id · 404 case not found |
| GET | `/api/cases/{case_id}/volumes/{kind}.nii.gz` | One 3D volume. `kind` = `flair`, `t1`, `t1gd`, `t2`, `reference`, `prediction`, `agreement` | 400 bad id or unknown kind · 404 case / reference / prediction missing |
| POST | `/api/upload` | Upload a 4-channel NIfTI, run the model, return `{id}` | 400 not `.nii`/`.nii.gz` · 413 over 300 MB · 422 not `(x, y, z, 4)` · 503 no model file |
| GET | `/api/cases/{case_id}/scene/{kind}.bin` | Surface meshes (brain + tumour shells) for the 3D view, as one binary file: 4-byte header length, JSON header, raw arrays. `kind` = `mri`, `reference`, `prediction`, `agreement` | 400 bad id or kind · 404 case or labels missing |
| GET | `/api/atlas` | Lobe names, colours, 3D label pins (`lobes.json`) | 404 atlas not built |
| GET | `/api/atlas/lobes.nii.gz` | The lobe map volume | 404 atlas not built |

### Caching

| What | How | Why |
| --- | --- | --- |
| Single MRI channels | Cut from the 4D file once, saved in `outputs/web_cache/{case}_{kind}.nii.gz` | NiiVue wants one 3D volume; cutting every time is slow |
| Agreement map | Saved in the cache; rebuilt if the prediction file is newer | Stays correct after a new prediction |
| 3D meshes | `outputs/web_cache/{case}_scene_{kind}.bin`; rebuilt if the scan, labels or atlas are newer | Building takes 2–4 s; reading the cache is instant |
| Compression | `GZipMiddleware` for responses over 1 KB | A mesh file shrinks from ~10 MB to ~3.4 MB |
| Model | `@lru_cache`: loaded on the first upload, then kept in memory | Fast after the first call |
| Atlas | `@lru_cache`: loaded once | Used by every summary |

### Security today

| Risk | Protection |
| --- | --- |
| Path traversal (asking for `../../secret`) | `case_id` must fully match `^(BRATS_\d{3}\|upload_[0-9a-f]{12})$` (`fullmatch`, so a trailing newline is refused too); `kind` must be in a fixed list. Tested in `tests/test_api.py` |
| Guessing someone's upload | Upload ids are random: 12 hex characters from `uuid4` |
| Huge uploads | 300 MB limit (but the file is read into memory before the check: a known issue) |
| Wrong file type | Must end in `.nii` / `.nii.gz` and load as a 4D NIfTI with 4 channels |
| Half-finished uploads | On any error the upload folder is deleted |
| Patient data | Only public de-identified data; uploads never leave the machine |

### Why a file system is enough today

- One user, one machine, about 5 cases.
- NIfTI files *are* the data; a database would only store their paths.
- No logins, no sharing, no history to query.
- Fewer moving parts = easier to learn and debug. See [ADR 0005](adr/0005-files-now-postgres-later.md).

### Request flows

```mermaid
sequenceDiagram
  autonumber
  participant U as Browser (React + NiiVue + three.js)
  participant A as FastAPI
  participant F as Files (data/, outputs/)
  Note over U,F: Open a case (CURRENT)
  U->>A: GET /api/cases
  A->>F: list imagesTr/, uploads/
  A-->>U: [{id, has_reference, has_prediction}]
  U->>A: GET /api/cases/BRATS_001/summary
  A->>F: read image header, labels, prediction, lobes
  A-->>U: volumes, Dice, hemisphere, lobes
  U->>A: GET /volumes/flair.nii.gz
  A->>F: cache hit? else cut channel 0 and save
  A-->>U: NIfTI file
  U->>A: GET /scene/reference.bin
  A->>F: cache hit? else marching cubes (2–4 s) and save
  A-->>U: meshes (gzip, ~3.4 MB)
  U->>U: three.js draws 3D, NiiVue draws slices
```

```mermaid
sequenceDiagram
  autonumber
  participant U as Browser
  participant A as FastAPI
  participant M as Model (in memory)
  participant F as outputs/uploads/
  Note over U,F: Upload a scan (CURRENT: synchronous)
  U->>A: POST /api/upload (file)
  A->>A: check extension and size
  A->>F: save, check shape (x, y, z, 4)
  A->>M: predict_labels (≈6 s on Apple GPU, slower on CPU)
  M-->>A: label map
  A->>F: save prediction.nii.gz
  A-->>U: {id: upload_…}
  Note over U,A: The request blocks until the model is done
```

Source: [`diagrams/request-flow.drawio`](diagrams/request-flow.drawio).

---

## Part 2 · PLANNED (future, not built)

> [!IMPORTANT]
> Everything below is a **plan**. None of it exists yet. It is sized for a portfolio demo under **$100 CAD in total**.

```mermaid
flowchart LR
  U["Browser"] --> CDN["Static frontend<br/>CDN (Vercel / Netlify / Cloudflare Pages)"]
  U -- "/api" --> API["FastAPI in Docker<br/>(Render / Fly.io / App Runner)"]
  API --> DB[("Postgres<br/>(Neon / Supabase)")]
  API --> OBJ[("Object storage<br/>S3 or R2")]
  API -- "enqueue job" --> Q[["Job queue<br/>(jobs table)"]]
  W["Worker<br/>runs the model"] -- "poll" --> Q
  W --> OBJ
  W --> DB
  REG[("Model registry<br/>GitHub Releases / HF Hub")] --> W
  classDef fe fill:#dbeafe,stroke:#2563eb,color:#000,stroke-dasharray:5 5
  classDef be fill:#dcfce7,stroke:#16a34a,color:#000,stroke-dasharray:5 5
  classDef ml fill:#ede9fe,stroke:#7c3aed,color:#000,stroke-dasharray:5 5
  classDef st fill:#ffedd5,stroke:#ea580c,color:#000,stroke-dasharray:5 5
  class CDN fe
  class API,Q be
  class W ml
  class DB,OBJ,REG st
```

Source: [`diagrams/architecture-planned.drawio`](diagrams/architecture-planned.drawio).

### Planned pieces

| Piece | Choice | Notes |
| --- | --- | --- |
| Frontend | `npm run build` → static files on a CDN: [Vercel][vercel], [Netlify][netlify] or [Cloudflare Pages][cfpages] | Free tiers exist; set `VITE_API_URL` |
| API | FastAPI in a Docker image on [Render][render], [Fly.io][fly] or [AWS App Runner][apprunner] | Small CPU instance; the model runs in the worker, not here |
| Object storage | [AWS S3][s3] or [Cloudflare R2][r2] | Scans, predictions, web cache, atlas. API hands out short-lived signed URLs |
| Database | Postgres on [Neon][neon] or [Supabase][supabase] | Metadata only; files stay in object storage |
| Queue | A `jobs` table with `SELECT … FOR UPDATE SKIP LOCKED` | No extra service needed at this size |
| Worker | Same Docker image, different command; CPU at first | Picks a job, runs the model, writes results |
| Model registry | [GitHub Releases][ghrel] or [Hugging Face Hub][hf] | Version and checksum stored in `model_versions` |

### Planned upload flow (background job)

```mermaid
sequenceDiagram
  autonumber
  participant U as Browser
  participant A as API
  participant S as Object storage
  participant D as Postgres
  participant W as Worker
  Note over U,W: PLANNED
  U->>A: POST /api/uploads (request a signed URL)
  A->>D: insert scan + job (status=queued)
  A-->>U: {job_id, upload_url}
  U->>S: PUT file to upload_url
  U->>A: POST /api/jobs/{id}/start
  loop every 2 s
    U->>A: GET /api/jobs/{id}
    A-->>U: {status: queued | running | done | failed}
  end
  W->>D: claim next queued job
  W->>S: read scan, write prediction
  W->>D: insert prediction, job status=done
```

### Planned database

```mermaid
erDiagram
  users ||--o{ cases : owns
  cases ||--|{ scans : has
  scans ||--o{ predictions : gets
  model_versions ||--o{ predictions : made
  scans ||--o{ jobs : queues
  jobs |o--o| predictions : produces
  users {
    uuid id PK
    text email UK
    timestamptz created_at
  }
  cases {
    uuid id PK
    text public_id UK "BRATS_001 or upload_xxx"
    text source "dataset | upload"
    uuid owner_id FK "nullable"
    timestamptz created_at
  }
  scans {
    uuid id PK
    uuid case_id FK
    text image_key "object storage key"
    text label_key "nullable"
    int_array shape
    real_array voxel_mm
    bigint size_bytes
    text sha256
    timestamptz created_at
  }
  model_versions {
    uuid id PK
    text name UK "segresnet-v1"
    text artifact_url
    text sha256
    jsonb metrics "test Dice per region"
    boolean is_active
    timestamptz created_at
  }
  predictions {
    uuid id PK
    uuid scan_id FK
    uuid model_version_id FK
    text label_key
    jsonb regions "mL and Dice"
    jsonb lobes
    int runtime_ms
    timestamptz created_at
  }
  jobs {
    uuid id PK
    uuid scan_id FK
    uuid prediction_id FK "nullable"
    text status "queued | running | done | failed"
    text error
    int attempts
    timestamptz created_at
    timestamptz started_at
    timestamptz finished_at
  }
```

**Indexes:** `cases(public_id)` unique · `scans(case_id)` · `predictions(scan_id, model_version_id)` unique · `jobs(status, created_at)` for the worker's "next job" query · `model_versions(is_active)` partial unique where `is_active`. `users` is optional (only if logins are added).

Source: [`diagrams/data-model.drawio`](diagrams/data-model.drawio).

### Monitoring and logging (planned)

| What | How |
| --- | --- |
| Logs | JSON logs to stdout; the host collects them |
| Health | `/api/health` checked by the host; alert if down |
| Metrics | Job queue length, job time, failures, model version in every log line |
| Errors | Store `jobs.error`; show a friendly message in the UI |

### Security (planned)

| Topic | Plan |
| --- | --- |
| No PHI | Only public research data. Uploads say "no real patient data". Delete uploads after 24 h |
| Upload limits | Size limit enforced by the signed URL and checked before reading; shape and type checked by the worker |
| CORS | Allow only the frontend's domain ([FastAPI CORS][cors]) |
| Rate limit | Per IP: for example 10 uploads per hour |
| Secrets | Database URL and storage keys in the host's secret store, never in Git |
| Storage | Private bucket, short-lived signed URLs |

### Cost plan (per month)

These are **budget caps**, not quotes. Check the linked pricing pages before signing up.

| Item | Plan | Budget cap / month |
| --- | --- | --- |
| Frontend CDN | Free tier | $0 |
| Database | Free tier | $0 |
| Object storage | Free tier or a few GB | $0–2 |
| API + worker host | Smallest paid instance, only while demoing | $0–7 |
| Training | Kaggle free GPU | $0 |
| **Total** | | **≤ $9 / month** → about 10 months of demo time inside $100 CAD |

### Trade-offs

| We chose | Alternative | Why |
| --- | --- | --- |
| Files on disk (now) | Postgres from day one | One user; files are the data. See [ADR 0005](adr/0005-files-now-postgres-later.md) |
| NiiVue in the browser | Server renders PNG slices | Real 3D, rotate and slice with no server work. See [ADR 0004](adr/0004-niivue-in-browser.md) |
| Meshes built on the server, drawn with three.js | Only NiiVue's volume render | Looks like a real brain; hover, click, cut. See [ADR 0007](adr/0007-threejs-realistic-view.md) |
| Train on Kaggle | Train on the laptop | Free GPU; laptop has no CUDA. See [ADR 0001](adr/0001-train-on-kaggle.md) |
| Postgres `jobs` table as a queue | Redis + Celery, SQS | One less service; enough for a demo |
| Synchronous upload (now) | Background jobs | Simple; fine for one user. Planned to change |
| Signed URLs to object storage | Stream files through the API | API stays small and cheap |
| CPU worker | GPU worker | A GPU host costs more than the whole budget per month |

### How it scales

| Users | What changes |
| --- | --- |
| **1** (today) | Laptop. Files. Synchronous upload. |
| **100** | Planned design above: CDN + 1 API + 1 worker + Postgres + object storage. Background jobs so uploads don't block. Cache volumes in object storage. |
| **10,000** | Several workers that scale with queue length; GPU workers or batched inference; a real queue (SQS or similar); CDN in front of object storage for volumes; read replicas; per-user quotas; logins. This is past the $100 budget. |

[vercel]: https://vercel.com/pricing
[netlify]: https://www.netlify.com/pricing/
[cfpages]: https://pages.cloudflare.com/
[render]: https://render.com/pricing
[fly]: https://fly.io/pricing/
[apprunner]: https://aws.amazon.com/apprunner/pricing/
[s3]: https://aws.amazon.com/s3/pricing/
[r2]: https://www.cloudflare.com/developer-platform/products/r2/
[neon]: https://neon.com/pricing
[supabase]: https://supabase.com/pricing
[ghrel]: https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases
[hf]: https://huggingface.co/docs/hub/models-uploading
[cors]: https://fastapi.tiangolo.com/tutorial/cors/
