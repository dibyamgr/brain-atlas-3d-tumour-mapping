"""Tests for the lobe atlas: area name -> lobe, label file parsing, tumour breakdown."""
import numpy as np
import pytest

from brain_atlas.atlas import lobe_breakdown


@pytest.mark.parametrize("area, lobe", [
    ("L_superior_frontal_gyrus", "Left frontal lobe"),
    ("R_precentral_gyrus", "Right frontal lobe"),
    ("L_gyrus_rectus", "Left frontal lobe"),
    ("R_middle_orbitofrontal_gyrus", "Right frontal lobe"),
    ("L_postcentral_gyrus", "Left parietal lobe"),
    ("R_precuneus", "Right parietal lobe"),          # must not become occipital ("cuneus")
    ("L_cuneus", "Left occipital lobe"),
    ("R_lingual_gyrus", "Right occipital lobe"),
    ("L_parahippocampal_gyrus", "Left temporal lobe"),
    ("R_hippocampus", "Right temporal lobe"),
    ("L_fusiform_gyrus", "Left temporal lobe"),
    ("R_insular_cortex", "Right insula"),
    ("L_cingulate_gyrus", "Left cingulate"),
    ("R_putamen", "Right deep grey matter"),
    ("cerebellum", "Cerebellum"),
    ("brainstem", "Brainstem"),
    ("left superior frontal gyrus", "Left frontal lobe"),   # spaces and full words work too
])
def test_lobe_for(lobe_script, area, lobe):
    assert lobe_script.lobe_for(area) == lobe


def test_lobe_for_unknown_returns_none(lobe_script):
    assert lobe_script.lobe_for("background") is None


def test_read_label_names_handles_quotes_and_colour_columns(lobe_script, tmp_path):
    f = tmp_path / "labels.txt"
    f.write_text('0\t"background"\t0\t0\t0\t0\n'
                 '21\t"L_superior_frontal_gyrus"\t255\t128\t128\t255\n'
                 "22 R superior frontal gyrus\n"
                 "181,cerebellum\n")
    assert lobe_script.read_label_names(f) == {
        21: "L_superior_frontal_gyrus", 22: "R superior frontal gyrus", 181: "cerebellum"}


def test_lobe_breakdown():
    lobes = np.zeros((10, 10, 10), np.uint8)
    lobes[:5] = 1           # lobe 1: first half
    lobes[5:9] = 2          # lobe 2
    tumour = np.zeros_like(lobes, dtype=bool)
    tumour[3:10, 0, 0] = True       # 7 voxels: 2 in lobe 1, 4 in lobe 2, 1 outside
    rows = lobe_breakdown(tumour, lobes, {1: "Left frontal lobe", 2: "Left parietal lobe"})
    assert rows == [
        {"name": "Left parietal lobe", "percent": 57.1},
        {"name": "Left frontal lobe", "percent": 28.6},
        {"name": "Outside the atlas", "percent": 14.3},
    ]


def test_lobe_breakdown_empty_tumour_and_wrong_grid():
    lobes = np.ones((4, 4, 4), np.uint8)
    assert lobe_breakdown(np.zeros((4, 4, 4), bool), lobes, {1: "x"}) == []
    with pytest.raises(ValueError):
        lobe_breakdown(np.zeros((3, 3, 3), bool), lobes, {1: "x"})
