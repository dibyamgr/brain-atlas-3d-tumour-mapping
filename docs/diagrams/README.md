# Diagrams

Editable sources in draw.io format. Open them in [diagrams.net](https://www.diagrams.net/), the [draw.io desktop app](https://github.com/jgraph/drawio-desktop), or the VS Code "Draw.io Integration" extension.

| File | What it shows | Status |
| --- | --- | --- |
| [architecture-current.drawio](architecture-current.drawio) | Browser ↔ FastAPI ↔ local files; Kaggle training; S3 dataset | CURRENT |
| [ml-pipeline.drawio](ml-pipeline.drawio) | Download → checks → split → training → validation → test → model → inference → label map | CURRENT |
| [request-flow.drawio](request-flow.drawio) | 3 pages: open a case, upload a scan (synchronous), upload with a background job | CURRENT + PLANNED |
| [architecture-planned.drawio](architecture-planned.drawio) | CDN, API in Docker, Postgres, object storage, queue, worker, model registry | PLANNED |
| [data-model.drawio](data-model.drawio) | ER diagram of the planned database | PLANNED |

**Colours:** blue = frontend · green = backend · purple = ML · orange = storage · grey dashed border = PLANNED.

Each doc also has a Mermaid version of these diagrams, which GitHub draws automatically.

## Export to SVG

To make `.svg` copies of the diagrams:

1. Install the desktop app: `brew install --cask drawio`
2. Export every file (the first page of each):
   ```bash
   cd docs/diagrams
   DRAWIO=/Applications/draw.io.app/Contents/MacOS/draw.io
   for f in *.drawio; do "$DRAWIO" -x -f svg -o "${f%.drawio}.svg" "$f"; done
   # request-flow.drawio has 3 pages: export pages 2 and 3 too (pages count from 0)
   "$DRAWIO" -x -f svg -p 1 -o request-flow-upload.svg request-flow.drawio
   "$DRAWIO" -x -f svg -p 2 -o request-flow-upload-planned.svg request-flow.drawio
   ```
   Or, in the app: **File → Export as → SVG**.
