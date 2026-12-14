"""Turn 3D masks (brain, tumour regions) into surface meshes for the realistic 3D view.

A mesh is a skin of small triangles wrapped around a 3D shape. We build it with
"marching cubes": an algorithm that walks through the voxel grid and places
triangles wherever a mask changes from outside (0) to inside (1).

Everything is sent to the browser as one small binary file (see pack_meshes),
with positions in millimetres, so it lines up with the NiiVue slices.

Educational project. Not for medical use.
"""
import json
import struct

import nibabel as nib
import numpy as np
from scipy import ndimage as ndi
from scipy import sparse
from skimage.measure import marching_cubes


def largest_component(mask: np.ndarray) -> np.ndarray:
    """Keep only the biggest connected blob (drops loose specks)."""
    labels, n = ndi.label(mask)
    if n <= 1:
        return mask
    sizes = np.bincount(labels.ravel())
    sizes[0] = 0
    return labels == sizes.argmax()


def brain_tissue_mask(t1: np.ndarray, brain: np.ndarray) -> np.ndarray:
    """The brain without the dark fluid (CSF) in its grooves, so the folds show.

    The scans are already skull-stripped. On T1 the fluid in the grooves (sulci) is
    dark, so dropping the darkest 15% of brain voxels opens the grooves up.
    Holes deep inside (the ventricles) are filled so only the outer surface remains.
    """
    tissue = brain & (t1 > np.percentile(t1[brain], 15))
    tissue = largest_component(tissue)
    return ndi.binary_fill_holes(tissue)


def tissue_field(t1: np.ndarray, brain: np.ndarray, tissue: np.ndarray) -> tuple:
    """A smooth number field whose 0.5 level is the brain surface.

    Building the surface from a yes/no mask leaves small "steps" from the voxel grid.
    Using the T1 brightness itself (a smooth number) lets marching cubes place each
    point between voxels, so the skin comes out smooth. Deep inside, the field is set
    high so the dark ventricles don't make inner surfaces.
    """
    level = np.percentile(t1[brain], 15)
    inside = (t1 / (2 * level)).astype(np.float32)                    # 0.5 = the 15% cut-off
    deep = ndi.binary_erosion(tissue, iterations=6)
    inside[deep] = np.maximum(inside[deep], 1.0)
    # The skull-stripping mask has hard, stepped edges. A blurred copy crosses 0.5
    # smoothly at the same place; taking the smaller of the two fields keeps the grooves
    # (from T1) and a smooth outer edge (from the blurred mask).
    edge = ndi.gaussian_filter(ndi.binary_dilation(tissue, iterations=1).astype(np.float32), 1.8)
    return np.minimum(inside, edge)


def surface(mask: np.ndarray, sigma=0.8):
    """Marching cubes on a lightly blurred mask. Blurring first gives a smooth skin
    instead of a blocky "Lego" look. Returns vertices (voxel units) and triangles."""
    if mask.sum() < 20:
        return None
    field = ndi.gaussian_filter(mask.astype(np.float32), sigma)   # mask may also be a number field
    verts, faces, _, _ = marching_cubes(field, 0.5)
    # marching_cubes winds triangles one way; flip so the outside faces outward in three.js
    return verts.astype(np.float32), faces[:, ::-1].astype(np.uint32)


def smooth_mesh(verts: np.ndarray, faces: np.ndarray, iterations: int = 15,
                lam: float = 0.5, mu: float = -0.53) -> np.ndarray:
    """Taubin smoothing: removes the "staircase" ridges left by the voxel grid.

    Each step moves every point a little toward the average of its neighbours (lam),
    then a little back (mu). Plain averaging would shrink the shape; the step back
    stops that, so the brain keeps its size and its folds.
    """
    n = len(verts)
    i = np.concatenate([faces[:, 0], faces[:, 1], faces[:, 2], faces[:, 1], faces[:, 2], faces[:, 0]])
    j = np.concatenate([faces[:, 1], faces[:, 2], faces[:, 0], faces[:, 0], faces[:, 1], faces[:, 2]])
    adj = sparse.coo_matrix((np.ones(len(i), np.float32), (i, j)), shape=(n, n)).tocsr()
    adj.data[:] = 1                                          # each neighbour counts once
    degree = np.asarray(adj.sum(axis=1)).ravel()
    average = sparse.diags(1 / np.maximum(degree, 1)) @ adj  # row i = mean of i's neighbours
    v = verts.astype(np.float64)
    for _ in range(iterations):
        v += lam * (average @ v - v)
        v += mu * (average @ v - v)
    return v.astype(np.float32)


def sulcal_depth(mask: np.ndarray, verts: np.ndarray, max_mm: float = 6.0) -> np.ndarray:
    """How deep each point sits inside a groove, 0 (on top of a fold) to 1 (deep).

    We blur the brain a lot to get a smooth "shrink-wrap" around it, then measure
    how far each surface point is from that wrap. The viewer darkens deep points,
    which is what makes the folds look real (like shadows in the grooves).
    """
    wrap = ndi.gaussian_filter(mask.astype(np.float32), 3.0) > 0.35
    dist = ndi.gaussian_filter(ndi.distance_transform_edt(wrap), 1.0)   # distance to the wrap's edge
    # Read the distance between voxels (trilinear), not at the nearest voxel: whole-voxel
    # steps would show up as rings of colour on the surface.
    depth = ndi.map_coordinates(dist, verts.T, order=1, mode="nearest")
    return np.clip(depth / max_mm, 0, 1).astype(np.float32)


def lobe_at(lobes: np.ndarray, verts: np.ndarray) -> np.ndarray:
    """The lobe number under each surface point. Points just outside the atlas
    take the nearest lobe, so the whole surface gets a colour."""
    _, (ii, jj, kk) = ndi.distance_transform_edt(lobes == 0, return_indices=True)
    ijk = np.clip(np.rint(verts).astype(int), 0, np.array(lobes.shape) - 1)
    i, j, k = ijk[:, 0], ijk[:, 1], ijk[:, 2]
    return lobes[ii[i, j, k], jj[i, j, k], kk[i, j, k]].astype(np.uint8)


def to_mm(verts: np.ndarray, affine: np.ndarray) -> np.ndarray:
    return nib.affines.apply_affine(affine, verts).astype(np.float32)


def tumour_shells(labels: np.ndarray) -> dict:
    """Nested tumour regions: whole tumour (1+2+3) around core (2+3) around enhancing (3).

    Showing nested shells (instead of each label alone) gives closed, smooth shapes:
    the yellow swelling wraps the red core, which wraps the cyan active rim.
    The key is the label value used by the legend toggles.
    """
    return {1: labels > 0, 2: (labels == 2) | (labels == 3), 3: labels == 3}


def pack_meshes(meshes: list, centre_mm) -> bytes:
    """One binary file: [4-byte header length][JSON header][raw arrays].

    The JSON lists each mesh and where its arrays start (byte offsets), so the
    browser can view the arrays directly with no parsing (Float32Array etc.).
    """
    header = {"centre_mm": [round(float(c), 2) for c in centre_mm], "meshes": []}
    blobs, offset = [], 0
    for mesh in meshes:
        entry = {k: v for k, v in mesh.items() if not isinstance(v, np.ndarray)}
        for key in ("positions", "indices", "depth", "lobe"):
            arr = mesh.get(key)
            if arr is None:
                continue
            raw = np.ascontiguousarray(arr).tobytes()
            entry[key] = {"offset": offset, "length": int(arr.size), "dtype": str(arr.dtype)}
            blobs.append(raw)
            pad = (-len(raw)) % 4                             # keep every array 4-byte aligned
            blobs.append(b"\0" * pad)
            offset += len(raw) + pad
        header["meshes"].append(entry)
    head = json.dumps(header).encode()
    head += b" " * ((-len(head)) % 4)
    return struct.pack("<I", len(head)) + head + b"".join(blobs)


def build_scene(image: nib.Nifti1Image, labels: np.ndarray | None, kind: str,
                lobes: np.ndarray | None) -> bytes:
    """Brain surface plus tumour (or agreement) meshes for one case, packed for the browser."""
    data = np.asarray(image.dataobj, dtype=np.float32)
    brain = data[..., 0] > 0
    tissue = brain_tissue_mask(data[..., 1], brain)
    affine = image.affine
    meshes = []

    # Many BraTS scans were taken as thick slices and stretched to 1 mm, which leaves
    # horizontal "stripes". Blurring a bit more along the head-to-foot axis (z) hides them.
    verts, faces = surface(tissue_field(data[..., 1], brain, tissue), sigma=(0.6, 0.6, 1.2))
    depth = sulcal_depth(tissue, verts)                      # measured before smoothing moves points
    brain_mesh = {"name": "brain", "kind": "brain", "value": 0,
                  "positions": to_mm(smooth_mesh(verts, faces, 12), affine), "indices": faces,
                  "depth": depth}
    if lobes is not None and lobes.shape == tissue.shape:
        brain_mesh["lobe"] = lobe_at(lobes, verts)
    meshes.append(brain_mesh)

    if labels is not None:
        regions = ({v: labels == v for v in (1, 2, 3)} if kind == "agreement"
                   else tumour_shells(labels))
        voxel_ml = float(np.prod(image.header.get_zooms()[:3])) / 1000
        for value, mask in regions.items():
            built = surface(mask, sigma=0.6)
            if built is None:
                continue
            verts, faces = built
            meshes.append({"name": f"{kind}_{value}", "kind": kind, "value": value,
                           "ml": round(float(mask.sum()) * voxel_ml, 1),
                           "positions": to_mm(smooth_mesh(verts, faces, 8), affine), "indices": faces})

    centre = to_mm(np.argwhere(brain).mean(axis=0)[None], affine)[0]
    return pack_meshes(meshes, centre)
