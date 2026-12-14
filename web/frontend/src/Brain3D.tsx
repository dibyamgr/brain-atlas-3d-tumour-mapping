// Realistic 3D view, drawn with three.js.
//
// The backend turns the scan into surface meshes (see brain_atlas/meshes.py):
// the brain's outer surface with its folds, plus the tumour regions as nested shells.
// Here we light them like real objects: a soft studio light, a glossy "wet" brain
// surface, and darker grooves (from the sulcal depth the backend measured).
//
// You can rotate, zoom, cut the brain open, hover to see names and click to move the
// linked slices to that point. Educational project. Not for medical use.
import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { CSS2DObject, CSS2DRenderer } from "three/addons/renderers/CSS2DRenderer.js";
import { api, type AtlasInfo, type LobeShare, type SceneKind } from "./api";
import type { LabelDef } from "./labels";

type Props = {
  caseId: string;
  kind: SceneKind;                       // which shapes to show with the brain
  legend: LabelDef[];                    // names and colours of the tumour shapes
  visible: Record<number, boolean>;
  overlayOpacity: number;
  brainOpacity: number;
  clipDepth: number;                     // 0 = whole brain, up to 1 = cut almost all away
  atlas: AtlasInfo | null;
  showLobes: boolean;
  callouts: LobeShare[];
  active: boolean;                       // false = hidden, so stop drawing
  onPick: (mm: [number, number, number]) => void;
};

type MeshInfo = {
  name: string; kind: string; value: number; ml?: number;
  positions: Float32Array; indices: Uint32Array; depth?: Float32Array; lobe?: Uint8Array;
};
type Cut = "front" | "top" | "side";

// Colours of real brain tissue: pale pink on top of each fold, darker red-brown in the grooves
const GYRUS = new THREE.Color("#dca597");
const SULCUS = new THREE.Color("#4a1f22");
const CUT_AXES: Record<Cut, THREE.Vector3> = {
  front: new THREE.Vector3(0, 0, 1),     // keep the back half, look in from the front
  top: new THREE.Vector3(0, -1, 0),      // keep the bottom half, look in from above
  side: new THREE.Vector3(1, 0, 0),      // keep one side, look in from the other
};

/**
 * Two small changes to three.js's standard material for the brain:
 * 1. Glass look: when see-through, edges seen side-on stay solid and surfaces facing you
 *    fade ("Fresnel" effect), like a glass model. The outline stays clear, the inside shows.
 * 2. When the brain is cut open, the inside of the skin is drawn darker, like a cavity.
 */
function glassShader(mat: THREE.MeshPhysicalMaterial) {
  mat.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace(
      "#include <opaque_fragment>",
      `if (!gl_FrontFacing) outgoingLight *= 0.32;
       float facing = abs(dot(normal, normalize(vViewPosition)));
       float fres = pow(1.0 - facing, 2.2);
       float glass = step(diffuseColor.a, 0.98);
       diffuseColor.a = mix(diffuseColor.a, clamp(mix(diffuseColor.a * 0.3, 1.0, fres), 0.0, 1.0), glass);
       #include <opaque_fragment>`);
  };
}

/** Read the binary file from /api/cases/{id}/scene/{kind}.bin (layout: brain_atlas/meshes.py). */
function parseScene(buf: ArrayBuffer) {
  const headLen = new DataView(buf).getUint32(0, true);
  const header = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, headLen)));
  const base = 4 + headLen;
  const view = (d: { offset: number; length: number; dtype: string }) =>
    d.dtype === "float32" ? new Float32Array(buf, base + d.offset, d.length)
      : d.dtype === "uint32" ? new Uint32Array(buf, base + d.offset, d.length)
        : new Uint8Array(buf, base + d.offset, d.length);
  const meshes: MeshInfo[] = header.meshes.map((m: Record<string, never>) => ({
    ...m,
    positions: view(m.positions), indices: view(m.indices),
    depth: m.depth ? view(m.depth) : undefined, lobe: m.lobe ? view(m.lobe) : undefined,
  }));
  return { centre: header.centre_mm as number[], meshes };
}

export default function Brain3D(p: Props) {
  const wrap = useRef<HTMLDivElement>(null);
  const tip = useRef<HTMLDivElement>(null);
  const world = useRef<ReturnType<typeof createWorld> | null>(null);
  const [loading, setLoading] = useState("");
  const [cut, setCut] = useState<Cut>("front");
  const [spin, setSpin] = useState(false);
  const props = useRef(p);
  props.current = p;

  // 1. Create the renderer, camera, lights and controls once
  useEffect(() => {
    const w = createWorld(wrap.current!, tip.current!, () => props.current);
    world.current = w;
    return () => w.dispose();
  }, []);

  // 2. Download and build the meshes when the case or the label source changes
  useEffect(() => {
    const ctrl = new AbortController();
    setLoading("Building 3D surfaces...");
    fetch(api.sceneUrl(p.caseId, p.kind), { signal: ctrl.signal })
      .then((r) => { if (!r.ok) throw new Error(r.statusText); return r.arrayBuffer(); })
      .then((buf) => { world.current!.setScene(parseScene(buf)); setLoading(""); })
      .catch((e) => { if (e.name !== "AbortError") setLoading(`Could not load 3D: ${e.message}`); });
    return () => ctrl.abort();
  }, [p.caseId, p.kind]);

  // 3. Cheap changes: colours, opacity, cut, labels. No downloading.
  useEffect(() => world.current?.restyle(),
    [p.visible, p.overlayOpacity, p.brainOpacity, p.clipDepth, p.showLobes, p.atlas, p.callouts, p.legend, cut]);
  useEffect(() => world.current?.setCut(cut), [cut]);
  useEffect(() => world.current?.setSpin(spin), [spin]);
  useEffect(() => world.current?.setActive(p.active), [p.active]);

  return (
    <div className="brain3d">
      <div ref={wrap} className="three-wrap" />
      <div ref={tip} className="tip" />
      <div className="toolbar">
        <span className="muted">Cut from</span>
        {(["front", "top", "side"] as Cut[]).map((c) => (
          <button key={c} className={c === cut ? "mini on" : "mini"} onClick={() => setCut(c)}>{c}</button>
        ))}
        <button className={spin ? "mini on" : "mini"} onClick={() => setSpin(!spin)} title="Turn slowly on its own">spin</button>
        <button className="mini" onClick={() => world.current?.resetView()} title="Back to the start view">reset</button>
      </div>
      {loading && <div className="loading">{loading}</div>}
    </div>
  );
}

// ---------------------------------------------------------------------------
// The three.js part. Kept outside React: React only tells it what changed.
// ---------------------------------------------------------------------------
function createWorld(host: HTMLDivElement, tip: HTMLDivElement, props: () => Props) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;      // film-like light, no harsh clipping
  renderer.toneMappingExposure = 0.85;
  renderer.localClippingEnabled = true;                    // lets us cut the brain open
  host.appendChild(renderer.domElement);

  const labels = new CSS2DRenderer();                     // HTML labels that follow 3D points
  labels.domElement.className = "three-labels";
  host.appendChild(labels.domElement);

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;   // soft studio reflections
  scene.environmentIntensity = 0.55;

  const key = new THREE.DirectionalLight("#fff1e6", 2.2);   // warm main light, top front
  key.position.set(-1, 2, -2);
  const rim = new THREE.DirectionalLight("#9fb4ff", 1.4);   // cool light from behind: edges glow
  rim.position.set(1.5, 0.5, 2.5);
  scene.add(key, rim, new THREE.HemisphereLight("#ffe9e0", "#1a1030", 0.35));

  const camera = new THREE.PerspectiveCamera(32, 1, 1, 3000);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;                           // smooth, weighted rotation
  controls.dampingFactor = 0.08;
  controls.minDistance = 120;
  controls.maxDistance = 900;
  controls.autoRotateSpeed = 1.2;

  // Scan coordinates are millimetres with z pointing up (to the top of the head).
  // three.js has y up, so we turn the whole brain -90 degrees around x.
  const outer = new THREE.Group();
  outer.rotation.x = -Math.PI / 2;
  const inner = new THREE.Group();                         // inner coordinates = scan millimetres
  outer.add(inner);
  scene.add(outer);

  const plane = new THREE.Plane(new THREE.Vector3(0, 0, 1), 1e4);
  let cutAxis = CUT_AXES.front;
  let meshes: { info: MeshInfo; mesh: THREE.Mesh }[] = [];
  // A see-through brain made of many folds would blend fold over fold and look muddy.
  // This invisible copy draws first and only records depth, so only the nearest layer
  // of the brain surface is blended over the tumour ("depth pre-pass").
  let depthOnly: THREE.Mesh | null = null;
  let pins: CSS2DObject[] = [];
  let radius = 90;
  let active = true;
  let homeDir = new THREE.Vector3(-0.55, 0.35, -0.75).normalize();
  let intro = 0;                                          // 0..1, the fly-in animation

  function resize() {
    const { clientWidth: w, clientHeight: h } = host;
    if (!w || !h) return;
    renderer.setSize(w, h);
    labels.setSize(w, h);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  const ro = new ResizeObserver(resize);
  ro.observe(host);

  function clear() {
    if (depthOnly) { inner.remove(depthOnly); (depthOnly.material as THREE.Material).dispose(); depthOnly = null; }
    for (const { mesh } of meshes) {
      inner.remove(mesh);
      mesh.geometry.dispose();
      (mesh.material as THREE.Material).dispose();
    }
    meshes = [];
  }

  function setScene(data: ReturnType<typeof parseScene>) {
    clear();
    inner.position.set(-data.centre[0], -data.centre[1], -data.centre[2]);
    for (const info of data.meshes) {
      const geo = new THREE.BufferGeometry();
      geo.setAttribute("position", new THREE.BufferAttribute(info.positions, 3));
      geo.setIndex(new THREE.BufferAttribute(info.indices, 1));
      geo.computeVertexNormals();                          // smooth shading from the triangles
      geo.computeBoundingSphere();
      const isBrain = info.kind === "brain";
      if (isBrain) {
        geo.setAttribute("color", new THREE.BufferAttribute(new Float32Array(info.positions.length), 3));
        radius = geo.boundingSphere!.radius;
      }
      const mat = new THREE.MeshPhysicalMaterial(isBrain
        ? { vertexColors: true, roughness: 0.48, clearcoat: 0.55, clearcoatRoughness: 0.35,
            sheen: 0.6, sheenColor: new THREE.Color("#ffc6b8"), sheenRoughness: 0.5,
            side: THREE.DoubleSide, clippingPlanes: [plane], clipShadows: true }
        : { roughness: 0.55, envMapIntensity: 0.3 });
      if (isBrain) glassShader(mat);
      const mesh = new THREE.Mesh(geo, mat);
      // Draw inner shapes first, the brain last, so see-through layers blend correctly
      mesh.renderOrder = isBrain ? 10 : 4 - info.value;
      inner.add(mesh);
      meshes.push({ info, mesh });
      if (isBrain) {
        depthOnly = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({
          colorWrite: false, transparent: true, clippingPlanes: [plane] }));
        depthOnly.renderOrder = 9;
        inner.add(depthOnly);
      }
    }
    // Start the camera on the tumour's side of the head, a little above
    const tumour = meshes.find((m) => m.info.kind !== "brain");
    homeDir = new THREE.Vector3(-0.55, 0.35, -0.75).normalize();
    if (tumour) {
      const c = tumour.mesh.geometry.boundingSphere!.center.clone();
      const w = inner.localToWorld(c.clone());
      if (w.length() > 10) homeDir = new THREE.Vector3(w.x, 0, w.z).normalize().multiplyScalar(0.85).add(new THREE.Vector3(0, 0.45, 0)).normalize();
    }
    restyle();
    resetView();
  }

  function resetView() {
    controls.target.set(0, 0, 0);
    camera.position.copy(homeDir).multiplyScalar(radius * 5.5);
    intro = 0.001;                                         // start the fly-in
  }

  function shade() {
    const brain = meshes.find((m) => m.info.kind === "brain");
    if (!brain) return;
    const p = props();
    const { depth, lobe } = brain.info;
    const colours = brain.mesh.geometry.getAttribute("color") as THREE.BufferAttribute;
    const lobeRgb = new Map(p.atlas?.lobes.map((l) => [l.value, new THREE.Color(`rgb(${l.rgb.join(",")})`)]) ?? []);
    const c = new THREE.Color();
    for (let i = 0; i < colours.count; i++) {
      const d = depth ? Math.pow(depth[i], 0.6) : 0;
      c.copy(GYRUS).lerp(SULCUS, d);
      const lc = p.showLobes && lobe ? lobeRgb.get(lobe[i]) : undefined;
      if (lc) c.lerp(lc, 0.55).multiplyScalar(1 - 0.45 * d);
      colours.setXYZ(i, c.r, c.g, c.b);
    }
    colours.needsUpdate = true;
  }

  function restyle() {
    const p = props();
    shade();
    for (const { info, mesh } of meshes) {
      const mat = mesh.material as THREE.MeshPhysicalMaterial;
      if (info.kind === "brain") {
        mat.opacity = p.brainOpacity;
        mat.transparent = p.brainOpacity < 0.98;
        mat.depthWrite = !mat.transparent;
        // Solid: show both sides, so a cut shows the inside. Glass: front faces only.
        mat.side = mat.transparent ? THREE.FrontSide : THREE.DoubleSide;
        if (depthOnly) depthOnly.visible = mat.transparent;
        mat.needsUpdate = true;
        continue;
      }
      const def = p.legend.find((d) => d.value === info.value);
      mesh.visible = !!def && p.visible[info.value] !== false;
      if (!def) continue;
      // The studio lights are bright, so a full-strength colour would burn out to white.
      // A darker base colour plus a faint glow keeps it the same colour as in the legend.
      mat.color.setRGB(def.rgb[0] / 255, def.rgb[1] / 255, def.rgb[2] / 255, THREE.SRGBColorSpace);
      mat.emissive.copy(mat.color).multiplyScalar(0.3);
      mat.color.multiplyScalar(0.35);
      // Nested shells: the outer swelling is mostly see-through, the core half see-through,
      // so the active (enhancing) part inside both still shows
      const base = info.kind === "agreement" ? 1 : info.value === 1 ? 0.3 : info.value === 2 ? 0.32 : 1;
      mat.opacity = base * p.overlayOpacity;
      mat.transparent = mat.opacity < 0.98;
      mat.depthWrite = !mat.transparent;
      mat.needsUpdate = true;
    }
    // Cut: move the plane from one side of the brain (nothing cut) to the other
    plane.normal.copy(cutAxis);
    plane.constant = p.clipDepth === 0 ? 1e4 : radius * (1 - 2 * p.clipDepth);
    updatePins();
  }

  function updatePins() {
    const p = props();
    for (const pin of pins) { inner.remove(pin); pin.element.remove(); }
    pins = [];
    if (!p.showLobes || !p.atlas) return;
    for (const share of p.callouts) {
      const lobe = p.atlas.lobes.find((l) => l.name === share.name);
      if (!lobe) continue;
      // Pins closer than 25 mm to an earlier pin are lifted one row, so names don't overlap
      const near = pins.filter((o) => o.position.distanceTo(new THREE.Vector3(...lobe.pin_mm)) < 25).length;
      const el = document.createElement("div");
      el.className = "pin";
      el.style.marginTop = `${-26 * near}px`;
      el.innerHTML = `<i style="background:rgb(${lobe.rgb.join(",")})"></i>${lobe.name} <b>${Math.round(share.percent)}%</b>`;
      const obj = new CSS2DObject(el);
      obj.position.set(lobe.pin_mm[0], lobe.pin_mm[1], lobe.pin_mm[2]);
      inner.add(obj);
      pins.push(obj);
    }
  }

  // ---- Hover and click -----------------------------------------------------
  const ray = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  let pointerIn = false;
  let downAt = { x: 0, y: 0 };

  function setPointer(e: PointerEvent) {
    const r = renderer.domElement.getBoundingClientRect();
    pointer.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    return r;
  }

  function hit() {
    ray.setFromCamera(pointer, camera);
    const targets = meshes.filter((m) => m.mesh.visible).map((m) => m.mesh);
    const hits = ray.intersectObjects(targets, false)
      .map((h) => ({ h, entry: meshes.find((m) => m.mesh === h.object)! }))
      .filter(({ h, entry }) => entry.info.kind !== "brain" || plane.distanceToPoint(h.point) >= 0);  // skip the cut-away part
    // Through a see-through brain, the tumour behind the glass is what you are pointing at
    const glass = props().brainOpacity < 0.98;
    return (glass && hits.find((x) => x.entry.info.kind !== "brain")) || hits[0] || null;
  }

  function describe(found: NonNullable<ReturnType<typeof hit>>) {
    const p = props();
    const { info } = found.entry;
    if (info.kind === "brain") {
      const v = info.lobe?.[found.h.face!.a];
      const name = p.atlas?.lobes.find((l) => l.value === v)?.name;
      return name ? `${name} <span>(approximate)</span>` : "Brain surface";
    }
    const def = p.legend.find((d) => d.value === info.value);
    const shell = info.kind === "agreement" ? "" : info.value === 1 ? " (whole tumour)" : info.value === 2 ? " (tumour core)" : "";
    return `${def?.name ?? info.name}${shell} <span>${info.ml ?? ""} mL</span>`;
  }

  function onMove(e: PointerEvent) {
    const r = setPointer(e);
    pointerIn = true;
    const found = e.buttons ? null : hit();
    tip.style.display = found ? "block" : "none";
    if (found) {
      tip.innerHTML = describe(found);
      tip.style.left = `${e.clientX - r.left + 14}px`;
      tip.style.top = `${e.clientY - r.top + 14}px`;
    }
    renderer.domElement.style.cursor = found ? "crosshair" : "grab";
  }
  function onDown(e: PointerEvent) {
    downAt = { x: e.clientX, y: e.clientY };
    intro = 0;                                           // the user takes over: stop the fly-in
  }
  function onUp(e: PointerEvent) {
    if (Math.hypot(e.clientX - downAt.x, e.clientY - downAt.y) > 4) return;   // that was a drag
    setPointer(e);
    const found = hit();
    if (!found) return;
    const mm = inner.worldToLocal(found.h.point.clone());
    props().onPick([mm.x, mm.y, mm.z]);
  }
  const onLeave = () => { pointerIn = false; tip.style.display = "none"; };
  const el = renderer.domElement;
  el.addEventListener("pointermove", onMove);
  el.addEventListener("pointerdown", onDown);
  el.addEventListener("pointerup", onUp);
  el.addEventListener("pointerleave", onLeave);

  // ---- Draw loop ---------------------------------------------------------------
  let frame = 0;
  function loop() {
    frame = requestAnimationFrame(loop);
    if (!active) return;
    if (intro > 0 && intro < 1) {                          // ease the camera in from far away
      intro = Math.min(1, intro + 0.018);
      const t = 1 - Math.pow(1 - intro, 3);
      camera.position.copy(homeDir).multiplyScalar(radius * (5.5 - 2.1 * t));
    }
    controls.update();
    renderer.render(scene, camera);
    labels.render(scene, camera);
    if (!pointerIn) tip.style.display = "none";
  }
  resize();
  loop();

  return {
    setScene,
    restyle,
    resetView,
    setCut(c: Cut) { cutAxis = CUT_AXES[c]; restyle(); },
    setSpin(on: boolean) { controls.autoRotate = on; },
    setActive(on: boolean) { active = on; if (on) resize(); },
    dispose() {
      cancelAnimationFrame(frame);
      ro.disconnect();
      el.removeEventListener("pointermove", onMove);
      el.removeEventListener("pointerdown", onDown);
      el.removeEventListener("pointerup", onUp);
      el.removeEventListener("pointerleave", onLeave);
      clear();
      for (const pin of pins) pin.element.remove();
      controls.dispose();
      pmrem.dispose();
      renderer.dispose();
      host.innerHTML = "";
    },
  };
}
