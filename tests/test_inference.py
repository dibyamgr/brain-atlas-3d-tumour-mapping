"""Tests for brain_atlas/inference.py that need no scans and no model file."""
import numpy as np
import pytest

from brain_atlas.inference import dice, region_report, regions_to_labels


def masks(shape=(4, 4, 4)):
    wt, tc, et = (np.zeros(shape, dtype=bool) for _ in range(3))
    return wt, tc, et


def test_regions_to_labels_paints_outside_in():
    wt, tc, et = masks()
    wt[0:3] = True          # whole tumour: slices 0, 1, 2
    tc[1:3] = True          # core: slices 1, 2
    et[2] = True            # enhancing: slice 2
    labels = regions_to_labels(tc=tc, wt=wt, et=et)
    assert labels.dtype == np.uint8
    assert (labels[0] == 1).all()      # edema only
    assert (labels[1] == 2).all()      # core, not enhancing
    assert (labels[2] == 3).all()      # enhancing wins
    assert (labels[3] == 0).all()      # background


def test_regions_to_labels_round_trip_matches_region_definitions():
    rng = np.random.default_rng(42)
    truth = rng.integers(0, 4, size=(6, 6, 6)).astype(np.uint8)
    labels = regions_to_labels(tc=np.isin(truth, [2, 3]), wt=truth > 0, et=truth == 3)
    assert np.array_equal(labels, truth)


def test_regions_to_labels_all_empty():
    wt, tc, et = masks()
    assert regions_to_labels(tc=tc, wt=wt, et=et).sum() == 0


@pytest.mark.parametrize("a, b, expected", [
    ([1, 1, 0, 0], [1, 1, 0, 0], 1.0),      # identical
    ([1, 1, 0, 0], [0, 0, 1, 1], 0.0),      # no overlap
    ([1, 1, 0, 0], [1, 0, 0, 0], 2 / 3),    # 2*1 / (2+1)
    ([0, 0, 0, 0], [0, 0, 0, 0], 1.0),      # both empty counts as perfect
    ([1, 0, 0, 0], [0, 0, 0, 0], 0.0),      # one empty
])
def test_dice(a, b, expected):
    assert dice(np.array(a, bool), np.array(b, bool)) == pytest.approx(expected)


def test_dice_is_symmetric():
    rng = np.random.default_rng(0)
    a, b = rng.random((5, 5, 5)) > 0.5, rng.random((5, 5, 5)) > 0.5
    assert dice(a, b) == pytest.approx(dice(b, a))


def test_region_report_volumes_and_missing_truth():
    pred = np.zeros((10, 10, 10), np.uint8)
    pred[:2] = 3                                       # 200 voxels of enhancing tumour
    report = region_report(pred, None, voxel_ml=0.001)  # 1 mm³ voxels
    assert report["ET"]["pred_ml"] == 0.2
    assert report["WT"]["pred_ml"] == 0.2
    assert report["ED"]["pred_ml"] == 0.0
    assert report["ET"]["dice"] is None and report["ET"]["ref_ml"] is None
