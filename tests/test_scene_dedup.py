import numpy as np

from pipeline_lib import scene_dedup as SD
from pipeline_lib.overlay_check import facecam_corner


def _frames(seed, n=10):
    r = np.random.default_rng(seed)
    base = r.uniform(0, 255, (54, 96))
    return [np.clip(np.kron(base + k * 3, np.ones((10, 10))) + r.normal(0, 2, (540, 960)), 0, 255) for k in range(n)]


def test_same_scene_other_upload_is_duplicate():
    a = SD.hashes(_frames(1))
    b = SD.hashes([f * 0.97 + 4 for f in _frames(1)])        # re-encode / slight grade change
    assert SD.find_duplicate(b, {"orig": {"h": a}}) == ("orig", 1.0)


def test_other_scene_same_movie_passes():
    a = SD.hashes(_frames(1))
    c = SD.hashes(_frames(2))
    assert SD.find_duplicate(c, {"orig": {"h": a}}) is None


def test_exclude_self_and_short_lists():
    a = SD.hashes(_frames(1))
    assert SD.find_duplicate(a, {"x": {"h": a}}, exclude="x") is None
    assert SD.find_duplicate(a[:2], {"y": {"h": a}}) is None


def test_flat_frames_ignored():
    assert SD.hashes([np.zeros((540, 960)), np.full((540, 960), 128.0)]) == []


def test_facecam_none_on_noise():
    assert facecam_corner(_frames(3, 6))["hit"] is False
