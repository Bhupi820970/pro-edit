"""Every test gets its own empty downloader claim register, and the (slow, whisper) download-time dialogue
check is off unless a test turns it on."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def _isolated_claims(tmp_path, monkeypatch):
    from pipeline_lib import clip_claims as CC
    d = tmp_path / "claims"
    monkeypatch.setattr(CC, "DIR", d)
    monkeypatch.setattr(CC, "FILE", d / "clip_claims.json")
    monkeypatch.setattr(CC, "LOCK", d / "clip_claims.lock")
    monkeypatch.setattr(CC, "MANIFEST_LOCK", d / "manifest.lock")
    monkeypatch.setenv("BOX_DIALOGUE_GATE", "0")
    yield
