from pathlib import Path
from unittest import mock

from pipeline_lib import sourcing
from pipeline_lib.sourcing import Sourcer


def _s():
    return Sourcer.__new__(Sourcer)


def test_strict_local_vet_rejects_overlay_and_check_errors():
    s = _s()
    with mock.patch("pipeline_lib.overlay_check.check_clip", return_value=(False, "static overlay", {})):
        r = s._strict_local_vet({"id": "a"}, Path("x.mp4"))
        assert r["accept"] is False and "static overlay" in r["reject_reasons"][0]
    with mock.patch("pipeline_lib.overlay_check.check_clip", side_effect=RuntimeError("boom")):
        assert s._strict_local_vet({"id": "a"}, Path("x.mp4"))["accept"] is False


def test_strict_local_vet_uses_whisper_when_dialogue_unknown():
    s = _s()
    with mock.patch("pipeline_lib.overlay_check.check_clip", return_value=(True, "clean", {})), \
            mock.patch.object(Sourcer, "_local_speech", return_value={"has_dialogue": True, "speech_s": 22.0}):
        r = s._strict_local_vet({"id": "a", "has_dialogue": None}, Path("x.mp4"))
        assert r["accept"] and r["has_dialogue"] is True and r["vet_via"].endswith("whisper")


def test_strict_local_vet_can_be_turned_off(monkeypatch):
    monkeypatch.setenv("PE_LOCAL_VET", "0")
    assert _s()._strict_local_vet({"id": "a"}, Path("x.mp4")) is None


def test_vet_wiring():
    src = Path(sourcing.__file__).read_text()
    assert "self._box_local_vet(e) or self._strict_local_vet(e, path)" in src
    assert 'res.get("checked_by") == "box-local" and e.get("has_dialogue") is None' in src
