// Colours and names for each label value in an overlay.
// One place to change them, used by the viewer and the sidebar legend.
import type { Lobe, Overlay } from "./api";

export type LabelDef = { value: number; name: string; rgb: [number, number, number]; hint: string };

export const TUMOUR_LABELS: LabelDef[] = [
  { value: 1, name: "Edema", rgb: [250, 204, 21], hint: "Swelling around the tumour (bright on FLAIR)" },
  { value: 2, name: "Non-enhancing core", rgb: [244, 63, 94], hint: "Dead or inactive centre" },
  { value: 3, name: "Enhancing tumour", rgb: [34, 211, 238], hint: "Active tumour, bright ring on T1gd" },
];

export const AGREEMENT_LABELS: LabelDef[] = [
  { value: 1, name: "Match", rgb: [74, 222, 128], hint: "Model and experts agree" },
  { value: 2, name: "False alarm", rgb: [248, 113, 113], hint: "Model says tumour, experts don't" },
  { value: 3, name: "Missed", rgb: [96, 165, 250], hint: "Experts say tumour, model doesn't" },
];

export function labelsFor(overlay: Overlay | null): LabelDef[] {
  if (overlay === null) return [];
  return overlay === "agreement" ? AGREEMENT_LABELS : TUMOUR_LABELS;
}

/** The lobe atlas uses the same legend shape as the tumour labels. */
export function lobeDefs(lobes: Lobe[]): LabelDef[] {
  return lobes.map((l) => ({ value: l.value, name: l.name, rgb: l.rgb, hint: "approximate, from the SRI24 atlas" }));
}

/** Build a NiiVue label colormap. Hidden labels get alpha 0 (fully transparent). */
export function labelColormap(defs: LabelDef[], visible: Record<number, boolean>) {
  const all = [{ value: 0, name: "", rgb: [0, 0, 0] as [number, number, number], hint: "" }, ...defs];
  return {
    R: all.map((d) => d.rgb[0]),
    G: all.map((d) => d.rgb[1]),
    B: all.map((d) => d.rgb[2]),
    A: all.map((d) => (d.value === 0 || visible[d.value] === false ? 0 : 255)),
    I: all.map((d) => d.value),
    labels: all.map((d) => d.name),
  };
}
