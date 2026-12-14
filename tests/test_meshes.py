"""Tests for brain_atlas/meshes.py with small made-up shapes. No scans needed."""
import json
import struct

import numpy as np
import pytest

from brain_atlas.meshes import (lobe_at, pack_meshes, smooth_mesh, sulcal_depth, surface,
                                tumour_shells)


def ball(radius=10, size=40):
    """A solid ball of 1s in a cube of 0s."""
    z, y, x = np.mgrid[:size, :size, :size] - size / 2
    return (x * x + y * y + z * z) <= radius * radius


def test_surface_wraps_a_ball():
    verts, faces = surface(ball(10))
    centre = verts.mean(axis=0)
    radii = np.linalg.norm(verts - centre, axis=1)
    assert abs(radii.mean() - 10) < 1.0                  # points sit on the ball's skin
    assert faces.dtype == np.uint32 and faces.max() < len(verts)


def test_surface_triangles_all_wind_the_same_way():
    # three.js uses the order of a triangle's corners to decide which side is the front.
    # If some triangles were wound the other way, holes would appear in the glass view.
    verts, faces = surface(ball(10))
    a, b, c = verts[faces[:, 0]], verts[faces[:, 1]], verts[faces[:, 2]]
    normals = np.cross(b - a, c - a)
    outward = ((a + b + c) / 3) - verts.mean(axis=0)
    agree = np.sign((normals * outward).sum(axis=1))
    assert abs(agree.mean()) > 0.99


def test_surface_skips_tiny_masks():
    tiny = np.zeros((10, 10, 10), bool)
    tiny[5, 5, 5] = True
    assert surface(tiny) is None


def test_taubin_smoothing_keeps_size():
    verts, faces = surface(ball(10), sigma=0.3)
    smooth = smooth_mesh(verts, faces, iterations=20)
    before = np.linalg.norm(verts - verts.mean(0), axis=1).mean()
    after = np.linalg.norm(smooth - smooth.mean(0), axis=1).mean()
    assert abs(after - before) / before < 0.03          # shrinks less than 3%


def test_sulcal_depth_is_between_0_and_1():
    mask = ball(12)
    verts, _ = surface(mask)
    depth = sulcal_depth(mask, verts)
    assert depth.min() >= 0 and depth.max() <= 1
    assert depth.mean() < 0.3                           # a ball has no deep grooves


def test_lobe_at_takes_the_nearest_lobe():
    lobes = np.zeros((20, 20, 20), np.uint8)
    lobes[:10] = 1
    lobes[10:15] = 2                                     # 15..19 is outside the atlas
    pts = np.array([[2, 5, 5], [12, 5, 5], [18, 5, 5]], np.float32)
    assert lobe_at(lobes, pts).tolist() == [1, 2, 2]


def test_tumour_shells_are_nested():
    labels = np.array([0, 1, 2, 3])
    shells = tumour_shells(labels)
    assert shells[1].tolist() == [False, True, True, True]    # whole tumour
    assert shells[2].tolist() == [False, False, True, True]   # core
    assert shells[3].tolist() == [False, False, False, True]  # enhancing


def test_pack_meshes_round_trip():
    pos = np.arange(9, dtype=np.float32)
    idx = np.array([0, 1, 2], np.uint32)
    lobe = np.array([4, 5, 6], np.uint8)                  # 3 bytes: forces padding
    blob = pack_meshes([{"name": "brain", "value": 0, "positions": pos, "indices": idx, "lobe": lobe},
                        {"name": "t", "value": 1, "positions": pos, "indices": idx}], [1, 2, 3])
    head_len = struct.unpack("<I", blob[:4])[0]
    head = json.loads(blob[4:4 + head_len])
    assert head["centre_mm"] == [1, 2, 3]
    base = 4 + head_len
    assert base % 4 == 0                                  # browsers need aligned arrays
    for mesh in head["meshes"]:
        for key, want in (("positions", pos), ("indices", idx)):
            d = mesh[key]
            assert d["offset"] % 4 == 0
            got = np.frombuffer(blob, dtype=d["dtype"], count=d["length"], offset=base + d["offset"])
            assert np.array_equal(got, want)
    d = head["meshes"][0]["lobe"]
    assert np.frombuffer(blob, np.uint8, d["length"], base + d["offset"]).tolist() == [4, 5, 6]


@pytest.mark.parametrize("kind", ["reference", "agreement"])
def test_build_scene_runs_on_a_fake_scan(kind):
    nib = pytest.importorskip("nibabel")
    from brain_atlas.meshes import build_scene
    data = np.zeros((40, 40, 40, 4), np.float32)
    brain = ball(15)
    data[brain] = np.random.default_rng(0).uniform(500, 1000, (brain.sum(), 4))
    labels = np.zeros((40, 40, 40), np.uint8)
    labels[ball(6)] = 1
    labels[ball(4)] = 3
    blob = build_scene(nib.Nifti1Image(data, np.eye(4)), labels, kind, None)
    head = json.loads(blob[4:4 + struct.unpack("<I", blob[:4])[0]])
    names = [m["name"] for m in head["meshes"]]
    assert names[0] == "brain" and len(names) >= 2
