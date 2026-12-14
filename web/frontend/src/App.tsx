// Brain Atlas web app: the page layout and the state that ties the parts together.
// Educational project. Not for medical use.
import { useEffect, useMemo, useState } from "react";
import { api, type AtlasInfo, type CaseInfo, type Overlay, type Sequence, type Summary } from "./api";
import { labelsFor } from "./labels";
import Viewer from "./Viewer";

type Mode = "mri" | Overlay;
const MODES: { id: Mode; label: string; needs: "none" | "ref" | "pred" | "both" }[] = [
  { id: "mri", label: "MRI only", needs: "none" },
  { id: "reference", label: "Expert labels", needs: "ref" },
  { id: "prediction", label: "Model prediction", needs: "pred" },
  { id: "agreement", label: "Prediction vs experts", needs: "both" },
];
const SEQUENCES: { id: Sequence; label: string; hint: string }[] = [
  { id: "flair", label: "FLAIR", hint: "swelling is bright" },
  { id: "t1", label: "T1", hint: "anatomy" },
  { id: "t1gd", label: "T1 + contrast", hint: "active tumour ring" },
  { id: "t2", label: "T2", hint: "fluid and tumour" },
];

// The URL remembers what you are looking at (e.g. ?case=BRATS_005&mode=reference),
// so you can bookmark or share an exact view.
const params = new URLSearchParams(window.location.search);

export default function App() {
  const [cases, setCases] = useState<CaseInfo[]>([]);
  const [caseId, setCaseId] = useState<string>(params.get("case") ?? "");
  const [summary, setSummary] = useState<Summary | null>(null);
  const [mode, setMode] = useState<Mode>((params.get("mode") as Mode) ?? "prediction");
  const [sequence, setSequence] = useState<Sequence>((params.get("seq") as Sequence) ?? "flair");
  const [visible, setVisible] = useState<Record<number, boolean>>({ 1: true, 2: true, 3: true });
  const [overlayOpacity, setOverlayOpacity] = useState(0.8);
  const [brainOpacity, setBrainOpacity] = useState(0.6);
  const [clipDepth, setClipDepth] = useState(0);
  const [status, setStatus] = useState("");
  const [atlas, setAtlas] = useState<AtlasInfo | null>(null);     // null = lobe atlas not built
  const [showLobes, setShowLobes] = useState(params.get("lobes") === "1");
  const [lobeOpacity, setLobeOpacity] = useState(0.35);

  const loadCases = (select?: string) =>
    api.cases().then((list) => {
      setCases(list);
      const wanted = select ?? params.get("case");
      const exists = list.some((c) => c.id === wanted);
      setCaseId(exists ? wanted! : list.find((c) => c.has_prediction)?.id ?? list[0]?.id ?? "");
    }).catch((e) => setStatus(`Backend not reachable: ${e.message}`));

  useEffect(() => {
    loadCases();
    api.atlas().then(setAtlas).catch(() => setAtlas(null));   // optional: the app works without it
  }, []);
  useEffect(() => {
    if (caseId) api.summary(caseId).then(setSummary).catch((e) => setStatus(e.message));
  }, [caseId]);

  // Keep the address bar in sync with the current view
  useEffect(() => {
    const look = new URLSearchParams(window.location.search).get("look");   // set by the 3D view
    if (caseId) window.history.replaceState(null, "", `?case=${caseId}&mode=${mode}&seq=${sequence}${showLobes ? "&lobes=1" : ""}${look ? `&look=${look}` : ""}`);
  }, [caseId, mode, sequence, showLobes]);

  const current = cases.find((c) => c.id === caseId);
  const allowed = (needs: string) =>
    needs === "none" ||
    (needs === "ref" && current?.has_reference) ||
    (needs === "pred" && current?.has_prediction) ||
    (needs === "both" && current?.has_reference && current?.has_prediction);

  // If the chosen mode isn't possible for this case, fall back to "MRI only"
  const activeMode: Mode = allowed(MODES.find((m) => m.id === mode)!.needs) ? mode : "mri";
  const overlay = activeMode === "mri" ? null : activeMode;
  const legend = useMemo(() => labelsFor(overlay), [overlay]);
  const tumourLobes = useMemo(
    () => (summary?.id === caseId ? summary.location?.lobes ?? [] : []), [summary, caseId]);
  const callouts = useMemo(() => tumourLobes.filter((l) => l.percent >= 5), [tumourLobes]);

  async function onUpload(file: File) {
    setStatus(`Uploading ${file.name} and running the model... (about a minute)`);
    try {
      const { id } = await api.upload(file);
      await loadCases(id);
      setMode("prediction");
      setStatus("Done. Uploaded scans have no expert labels, so only the prediction is shown.");
    } catch (e) {
      setStatus(`Upload failed: ${(e as Error).message}`);
    }
  }

  return (
    <div className="app">
      {/* ---------------- left: controls ---------------- */}
      <aside className="sidebar">
        <div className="brand">
          <div className="logo">◉</div>
          <div>
            <h1>Brain Atlas</h1>
            <p className="muted">3D brain tumour explorer</p>
          </div>
        </div>

        <section>
          <h2>01 / Scan</h2>
          <select value={caseId} onChange={(e) => setCaseId(e.target.value)}>
            {cases.map((c) => (
              <option key={c.id} value={c.id}>
                {c.id} {c.source === "upload" ? "(uploaded)" : ""} {c.has_prediction ? "" : "(no prediction)"}
              </option>
            ))}
          </select>
          <label className="upload">
            Load your own MRI (.nii.gz, 4 channels)
            <input type="file" accept=".nii,.nii.gz,.gz" onChange={(e) => e.target.files?.[0] && onUpload(e.target.files[0])} />
          </label>
          <p className="fine">Public de-identified data, 240 x 240 x 155 voxels, 1 mm.</p>
        </section>

        <section>
          <h2>02 / MRI type</h2>
          <div className="chips">
            {SEQUENCES.map((s) => (
              <button key={s.id} className={s.id === sequence ? "chip on" : "chip"} onClick={() => setSequence(s.id)} title={s.hint}>
                {s.label}
              </button>
            ))}
          </div>
          <p className="fine">{SEQUENCES.find((s) => s.id === sequence)!.hint}</p>
        </section>

        <section>
          <h2>03 / Regions</h2>
          {legend.length === 0 && <p className="fine">Choose a view with labels to see regions.</p>}
          {legend.map((d) => (
            <label key={d.value} className="region" title={d.hint}>
              <input type="checkbox" checked={visible[d.value] !== false}
                onChange={(e) => setVisible({ ...visible, [d.value]: e.target.checked })} />
              <span className="swatch" style={{ background: `rgb(${d.rgb.join(",")})` }} />
              <span>{d.name}</span>
            </label>
          ))}
        </section>

        <section>
          <h2>04 / Look inside</h2>
          <Slider label="Brain opacity (3D)" value={brainOpacity} onChange={setBrainOpacity} />
          <Slider label="Label opacity" value={overlayOpacity} onChange={setOverlayOpacity} />
          <Slider label="Slice through 3D" value={clipDepth} onChange={setClipDepth} />
        </section>

        <section>
          <h2>05 / Brain lobes</h2>
          {atlas ? (
            <>
              <label className="region">
                <input type="checkbox" checked={showLobes} onChange={(e) => setShowLobes(e.target.checked)} />
                <span>Colour the brain by lobe</span>
              </label>
              {showLobes && <Slider label="Lobe opacity" value={lobeOpacity} onChange={setLobeOpacity} />}
              <p className="fine">Lobe colours show on the slices. The 3D view names the lobes the tumour touches. Approximate: tumours push the brain out of shape.</p>
            </>
          ) : (
            <p className="fine">Lobe atlas not built yet. Run <code>python scripts/build_lobe_atlas.py</code>.</p>
          )}
        </section>
      </aside>

      {/* ---------------- centre: views ---------------- */}
      <main className="main">
        <nav className="tabs">
          {MODES.map((m) => (
            <button key={m.id} disabled={!allowed(m.needs)} className={m.id === activeMode ? "tab on" : "tab"} onClick={() => setMode(m.id)}>
              {m.label}
            </button>
          ))}
        </nav>
        {status && <div className="status">{status}</div>}
        {caseId && (
          <Viewer caseId={caseId} sequence={sequence} overlay={overlay} visible={visible}
            overlayOpacity={overlayOpacity} brainOpacity={brainOpacity} clipDepth={clipDepth}
            focusMm={summary?.id === caseId ? summary.location?.centre_mm : undefined}
            atlas={atlas} showLobes={showLobes} lobeOpacity={lobeOpacity} callouts={callouts} />
        )}
      </main>

      {/* ---------------- right: numbers ---------------- */}
      <aside className="metrics">
        <h2>Measurements</h2>
        {summary?.regions ? (
          <table>
            <thead>
              <tr><th>Region</th><th>Model mL</th><th>Experts mL</th><th>Dice</th></tr>
            </thead>
            <tbody>
              {(["WT", "TC", "ET", "ED"] as const).map((k) => {
                const r = summary.regions![k];
                return (
                  <tr key={k}>
                    <td title={REGION_NAMES[k]}>{k}</td>
                    <td>{r.pred_ml ?? "-"}</td>
                    <td>{r.ref_ml ?? "-"}</td>
                    <td className={diceClass(r.dice)}>{r.dice === null ? "-" : r.dice.toFixed(2)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        ) : (
          <p className="fine">No labels for this scan yet.</p>
        )}
        <dl className="keys">
          <dt>WT</dt><dd>Whole tumour: everything abnormal</dd>
          <dt>TC</dt><dd>Tumour core: non-enhancing + enhancing</dd>
          <dt>ET</dt><dd>Enhancing tumour: the active part</dd>
          <dt>ED</dt><dd>Edema: swelling only</dd>
        </dl>
        {summary?.location && (
          <div className="where">
            <h3>Where is the tumour?</h3>
            <p>Centre: <b>{summary.location.hemisphere} hemisphere</b></p>
            {tumourLobes.length > 0 && (
              <ul className="lobes">
                {tumourLobes.slice(0, 5).map((l) => {
                  const rgb = atlas?.lobes.find((a) => a.name === l.name)?.rgb;
                  return (
                    <li key={l.name}>
                      <span className="swatch" style={{ background: rgb ? `rgb(${rgb.join(",")})` : "transparent" }} />
                      <span>{l.name}</span>
                      <span className="pct">{l.percent.toFixed(0)}%</span>
                    </li>
                  );
                })}
              </ul>
            )}
            <p className="fine">
              Share of the {summary.location.based_on === "experts" ? "experts'" : "model's"} tumour outline in each lobe.
              Approximate, from the SRI24 / LPBA40 atlas.
            </p>
          </div>
        )}
        <div className="readme">
          <h3>How to read this</h3>
          <p><b>Dice</b> is the overlap between the model and the experts: 1.00 is perfect, 0 is none.</p>
          <p>Volumes come from counting voxels: each voxel is 1 mm³, so 1,000 voxels = 1 mL.</p>
          <p className="warn">Educational research project. Not a medical device. Not for diagnosis.</p>
        </div>
      </aside>
    </div>
  );
}

const REGION_NAMES = { WT: "Whole tumour", TC: "Tumour core", ET: "Enhancing tumour", ED: "Edema" };

function diceClass(d: number | null) {
  if (d === null) return "";
  return d >= 0.8 ? "good" : d >= 0.5 ? "ok" : "low";
}

function Slider(p: { label: string; value: number; onChange: (v: number) => void }) {
  return (
    <label className="slider">
      <span>{p.label}</span>
      <input type="range" min={0} max={1} step={0.01} value={p.value} onChange={(e) => p.onChange(Number(e.target.value))} />
    </label>
  );
}
