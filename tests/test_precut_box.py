"""1st pre-cut (BiBi Dec 5, t135u): box whisper + overlay check means no Gemini vet for that clip."""
from pathlib import Path
from pipeline_lib.sourcing import Sourcer

BOX = {"id": "x1", "via": "box-fetch", "box_checks": {"overlay": "clean", "whisper": "small"},
       "has_dialogue": True, "speech_s": 42.0}


def test_precut_vet_used_for_whispered_box_clip():
    r = Sourcer._box_precut_vet(dict(BOX))
    assert r and r["accept"] and r["has_dialogue"] is True and r["checked_by"] == "box-local"
    assert "whisper" in r["vet_via"]


def test_no_whisper_still_goes_to_gemini():
    e = dict(BOX, box_checks={"overlay": "clean"})
    assert Sourcer._box_precut_vet(e) is None
    assert Sourcer._box_precut_vet(dict(BOX, has_dialogue=None)) is None


def test_off_switch(monkeypatch):
    monkeypatch.setenv("PRECUT_TRUST_BOX", "0")
    assert Sourcer._box_precut_vet(dict(BOX)) is None


def test_box_fetch_records_whisper():
    s = (Path(__file__).resolve().parent.parent / "box_fetch.py").read_text()
    assert "speech = speech_scan(f)" in s and '"whisper": speech["model"]' in s
