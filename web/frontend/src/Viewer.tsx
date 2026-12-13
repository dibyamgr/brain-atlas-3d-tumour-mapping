// The two NiiVue canvases: a big 3D render on top, and three linked slices below.
// NiiVue draws NIfTI brain scans directly in the browser with WebGL.
import { useEffect, useRef, useState } from "react";
import { LabelLineTerminator, LabelTextAlignment, Niivue, NVLabel3DStyle, SLICE_TYPE, MULTIPLANAR_TYPE } from "@niivue/niivue";
import { api, type AtlasInfo, type LobeShare, type Overlay, type Sequence } from "./api";
import { labelColormap, labelsFor, lobeDefs } from "./labels";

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

export default function Viewer(p: Props) {
  const canvas3d = useRef<HTMLCanvasElement>(null);
  const canvas2d = useRef<HTMLCanvasElement>(null);
  const nv3d = useRef<Niivue | null>(null);
  const nv2d = useRef<Niivue | null>(null);
  const [hover, setHover] = useState("Click a slice to move the crosshair");
  const [loading, setLoading] = useState(false);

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
    Promise.all([nv3d.current!.loadVolumes([mri, ...tumour]), nv2d.current!.loadVolumes([mri, ...lobes, ...tumour])])
      .then(() => {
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
    if (!v2 || !p.focusMm || v2.volumes.length === 0) return;
    v2.scene.crosshairPos = v2.mm2frac(p.focusMm as [number, number, number]);
    v2.updateGLVolume();
  }
  useEffect(focusOnTumour, [p.focusMm?.join(",")]);

  function applyStyle() {
    for (const nv of [nv3d.current, nv2d.current]) {
      if (!nv || nv.volumes.length === 0) continue;
      nv.volumes.forEach((vol, i) => {
        if (i === 0) return;                       // the MRI itself
        if (vol.name === LOBES_NAME && p.atlas) {
          vol.setColormapLabel(labelColormap(lobeDefs(p.atlas.lobes), {}));
          nv.setOpacity(i, p.lobeOpacity);
        } else {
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
          <span className="muted">drag to rotate, scroll to zoom</span>
        </div>
        <div className="canvas-wrap"><canvas ref={canvas3d} /></div>
        {loading && <div className="loading">Loading scan...</div>}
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
