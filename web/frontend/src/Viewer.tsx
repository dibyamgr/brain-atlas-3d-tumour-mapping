// The two NiiVue canvases: a big 3D render on top, and three linked slices below.
// NiiVue draws NIfTI brain scans directly in the browser with WebGL.
import { useEffect, useRef, useState } from "react";
import { LabelLineTerminator, LabelTextAlignment, Niivue, NVLabel3DStyle, SLICE_TYPE, MULTIPLANAR_TYPE } from "@niivue/niivue";
import { api, type AtlasInfo, type LobeShare, type Overlay, type Sequence } from "./api";
import { labelColormap, labelsFor, lobeDefs } from "./labels";
import Brain3D from "./Brain3D";

type Props = {
  caseId: string;
  sequence: Sequence;
  overlay: Overlay | null;               // null = "MRI only"
  visible: Record<number, boolean>;      // which label values are shown
  overlayOpacity: number;                // 0..1
  brainOpacity: number;                  // 0..1, 3D view only
  clipDepth: number;                     // 0 = no slicing, otherwise 0.05..1
  focusMm?: number[];                    // tumour centre in mm: slices jump there on load
  atlas: AtlasInfo | null;               // lobe names and colours (null = atlas not built)
  showLobes: boolean;                    // colour the brain by lobe
  lobeOpacity: number;                   // 0..1
  callouts: LobeShare[];                 // lobes to name in 3D (the ones the tumour touches)
};

const BACKGROUND = [0.055, 0.043, 0.11, 1]; // deep violet
const LOBES_NAME = "lobes.nii.gz";
type Look = "realistic" | "volume";
const startLook: Look = new URLSearchParams(window.location.search).get("look") === "volume" ? "volume" : "realistic";

export default function Viewer(p: Props) {
  const canvas3d = useRef<HTMLCanvasElement>(null);
  const canvas2d = useRef<HTMLCanvasElement>(null);
  const nv3d = useRef<Niivue | null>(null);
  const nv2d = useRef<Niivue | null>(null);
  const [hover, setHover] = useState("Click a slice to move the crosshair");
  const [loading, setLoading] = useState(false);
  // "realistic": three.js surfaces (Brain3D). "volume": NiiVue's see-through volume render.
  const [look, setLook] = useState<Look>(startLook);
  // NiiVue loads must not overlap: two loadVolumes() calls at once can leave an extra
  // copy of the MRI on top (it hid the tumour). So loads wait in line, one at a time.
  const loadQueue = useRef<Promise<unknown>>(Promise.resolve());
  // The tumour centre can arrive after the scan starts loading, so keep the latest value in a ref
  const focusMm = useRef(p.focusMm);
  focusMm.current = p.focusMm;

  // 1. Create the two viewers once, when the component first appears
  useEffect(() => {
    const view3d = new Niivue({ backColor: BACKGROUND, show3Dcrosshair: false, isOrientCube: true,
      legendBackgroundColor: [0.11, 0.086, 0.21, 0.85], legendTextColor: [0.93, 0.91, 1, 1] });
    const view2d = new Niivue({ backColor: BACKGROUND, crosshairColor: [0.55, 0.36, 0.96, 1] });
    view3d.attachToCanvas(canvas3d.current!);
    view2d.attachToCanvas(canvas2d.current!);
    view3d.setSliceType(SLICE_TYPE.RENDER);
    view2d.setSliceType(SLICE_TYPE.MULTIPLANAR);
    view2d.setMultiplanarLayout(MULTIPLANAR_TYPE.ROW);
    view2d.opts.multiplanarShowRender = 0;           // slices only, the 3D lives above
    // Clicking a slice moves the crosshair in both views
    view2d.broadcastTo(view3d, { "2d": true, "3d": false });
    view2d.onLocationChange = (loc) => setHover((loc as { string: string }).string);
    nv3d.current = view3d;
    nv2d.current = view2d;
  }, []);

  // 2. (Re)load volumes when the case, MRI type, overlay or lobe layer changes.
  //    Order matters: later volumes are drawn on top, so the tumour goes last.
  //    Lobe colours go on the slices only: in 3D they would paint over the whole
  //    brain surface and hide the tumour, so the 3D view names the lobes instead.
  const withLobes = p.showLobes && p.atlas !== null;
  useEffect(() => {
    const mri = { url: api.volumeUrl(p.caseId, p.sequence), colormap: "gray", name: `${p.sequence}.nii.gz` };
    const tumour = p.overlay ? [{ url: api.volumeUrl(p.caseId, p.overlay), colormap: "gray", name: `${p.overlay}.nii.gz` }] : [];
    const lobes = withLobes ? [{ url: api.atlasUrl, colormap: "gray", name: LOBES_NAME }] : [];
    let cancelled = false;
    setLoading(true);
    loadQueue.current = loadQueue.current
      .then(async () => {
        if (cancelled) return;                     // a newer request replaced this one
        await Promise.all([nv3d.current!.loadVolumes([mri, ...tumour]), nv2d.current!.loadVolumes([mri, ...lobes, ...tumour])]);
        if (cancelled) return;
        applyStyle();
        focusOnTumour();
      })
      .catch((e) => setHover(`Could not load: ${e.message ?? e}`))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [p.caseId, p.sequence, p.overlay, withLobes]);

  // 3. Cheap visual changes: no reloading needed
  useEffect(applyStyle, [p.visible, p.overlayOpacity, p.brainOpacity, p.clipDepth, p.lobeOpacity]);

  // 4. Lobe names in 3D: a side panel with a line from each name to a pin on that lobe
  useEffect(() => {
    const v3 = nv3d.current;
    if (!v3) return;
    v3.document.labels = [];
    if (withLobes) {
      for (const share of p.callouts) {
        const lobe = p.atlas!.lobes.find((l) => l.name === share.name);
        if (!lobe) continue;                       // e.g. "Outside the atlas" has no pin
        const colour = [...lobe.rgb.map((c) => c / 255), 1];
        const style = new NVLabel3DStyle([0.93, 0.91, 1, 1], 0.9, LabelTextAlignment.LEFT, 2, colour,
          LabelLineTerminator.CIRCLE, 0.7, colour);
        v3.addLabel(`${lobe.name} ${Math.round(share.percent)}%`, style, lobe.pin_mm);
      }
    }
    v3.drawScene();
  }, [withLobes, p.atlas, p.callouts]);

  // Move the crosshair to the tumour so the slices open on something interesting
  function focusOnTumour() {
    const v2 = nv2d.current;
    if (!v2 || !focusMm.current || v2.volumes.length === 0) return;
    v2.scene.crosshairPos = v2.mm2frac(focusMm.current as [number, number, number]);
    v2.updateGLVolume();
  }
  useEffect(focusOnTumour, [p.focusMm?.join(",")]);

  // NiiVue can't measure a hidden canvas, so redraw it when the Volume look is switched on
  useEffect(() => {
    const url = new URL(window.location.href);               // remember the look in the address
    if (look === "volume") url.searchParams.set("look", "volume"); else url.searchParams.delete("look");
    window.history.replaceState(null, "", url);
    if (look !== "volume" || !nv3d.current) return;
    nv3d.current.resizeListener();
    applyStyle();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [look]);

  // Clicking a point in the realistic 3D view moves the slices to it
  function jumpTo(mm: [number, number, number]) {
    const v2 = nv2d.current;
    if (!v2 || v2.volumes.length === 0) return;
    v2.scene.crosshairPos = v2.mm2frac(mm);
    v2.updateGLVolume();
    setHover(`3D pick: ${mm.map((v) => v.toFixed(0)).join(", ")} mm`);
  }

  function applyStyle() {
    for (const nv of [nv3d.current, nv2d.current]) {
      if (!nv || nv.volumes.length === 0) continue;
      // Style each layer by its name, not its position: if two loads overlap (fast clicking),
      // the MRI could otherwise get the label colours and turn one flat colour.
      nv.volumes.forEach((vol, i) => {
        if (vol.name === LOBES_NAME && p.atlas) {
          vol.setColormapLabel(labelColormap(lobeDefs(p.atlas.lobes), {}));
          nv.setOpacity(i, p.lobeOpacity);
        } else if (p.overlay && vol.name === `${p.overlay}.nii.gz`) {
          vol.setColormapLabel(labelColormap(labelsFor(p.overlay), p.visible));
          nv.setOpacity(i, p.overlayOpacity);
        }
      });
      nv.updateGLVolume();
    }
    const v3 = nv3d.current;
    if (v3 && v3.volumes.length > 0) {
      v3.setOpacity(0, p.brainOpacity);
      // depth > 2 switches clipping off; otherwise cut away the front of the brain
      v3.setClipPlane(p.clipDepth === 0 ? [2, 0, 0] : [1 - 2 * p.clipDepth, 270, 0]);
    }
  }

  return (
    <div className="viewer">
      <div className="panel viewer3d">
        <div className="panel-head">
          <span className="kicker">3D view</span>
          <span className="muted">
            {look === "realistic" ? "drag to rotate, scroll to zoom, click to move the slices" : "drag to rotate, scroll to zoom"}
          </span>
          <span className="looks">
            {(["realistic", "volume"] as Look[]).map((l) => (
              <button key={l} className={l === look ? "mini on" : "mini"} onClick={() => setLook(l)}
                title={l === "realistic" ? "Surfaces lit like real objects (three.js)" : "See-through scan render (NiiVue)"}>
                {l === "realistic" ? "Realistic" : "Volume"}
              </button>
            ))}
          </span>
        </div>
        <div className="canvas-wrap">
          <div className={look === "volume" ? "layer" : "layer off"}><canvas ref={canvas3d} /></div>
          <div className={look === "realistic" ? "layer" : "layer off"}>
            <Brain3D caseId={p.caseId} kind={p.overlay ?? "mri"} legend={labelsFor(p.overlay)} visible={p.visible}
              overlayOpacity={p.overlayOpacity} brainOpacity={p.brainOpacity} clipDepth={p.clipDepth}
              atlas={p.atlas} showLobes={withLobes} callouts={p.callouts} active={look === "realistic"} onPick={jumpTo} />
          </div>
        </div>
        {loading && look === "volume" && <div className="loading">Loading scan...</div>}
      </div>
      <div className="panel viewer2d">
        <div className="panel-head">
          <span className="kicker">Linked slices</span>
          <span className="muted">axial, coronal, sagittal</span>
        </div>
        <div className="canvas-wrap"><canvas ref={canvas2d} /></div>
        <div className="hover">{hover}</div>
      </div>
    </div>
  );
}
