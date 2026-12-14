// All calls to the FastAPI backend live here, so components never build URLs by hand.

export type CaseInfo = {
  id: string;
  source: "dataset" | "upload";
  has_reference: boolean;
  has_prediction: boolean;
};

export type RegionScore = { pred_ml: number | null; ref_ml: number | null; dice: number | null };

export type Summary = {
  id: string;
  shape: number[];
  voxel_mm: number[];
  has_reference: boolean;
  has_prediction: boolean;
  regions: Record<"WT" | "TC" | "ET" | "ED", RegionScore> | null;
  location: {
    hemisphere: "left" | "right";
    centre_mm: number[];
    lobes: LobeShare[] | null;           // null when the atlas isn't built
    based_on: "experts" | "model";      // which tumour outline the location comes from
  } | null;
};

// How much of the tumour sits in one lobe (approximate, from the SRI24 atlas)
export type LobeShare = { name: string; percent: number };

// One lobe in data/atlas/lobes.json: its number in the lobe map, colour and 3D label pin
export type Lobe = { value: number; name: string; rgb: [number, number, number]; pin_mm: number[]; ml: number };
export type AtlasInfo = { source: string; citation: string; lobes: Lobe[] };

export type Sequence = "flair" | "t1" | "t1gd" | "t2";
export type Overlay = "reference" | "prediction" | "agreement";
export type SceneKind = "mri" | Overlay;   // which shapes the realistic 3D view shows with the brain

async function getJson<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) throw new Error((await res.json()).detail ?? res.statusText);
  return res.json();
}

export const api = {
  cases: () => getJson<CaseInfo[]>("/api/cases"),
  summary: (id: string) => getJson<Summary>(`/api/cases/${id}/summary`),
  volumeUrl: (id: string, kind: Sequence | Overlay) => `/api/cases/${id}/volumes/${kind}.nii.gz`,
  atlas: () => getJson<AtlasInfo>("/api/atlas"),
  atlasUrl: "/api/atlas/lobes.nii.gz",
  sceneUrl: (id: string, kind: SceneKind) => `/api/cases/${id}/scene/${kind}.bin`,
  async upload(file: File): Promise<{ id: string }> {
    const body = new FormData();
    body.append("file", file);
    const res = await fetch("/api/upload", { method: "POST", body });
    if (!res.ok) throw new Error((await res.json()).detail ?? res.statusText);
    return res.json();
  },
};
