"""BiBi Dec 8 2026 (t633u): the closing 9-10 s flashback shows the NAMED LEAD only (riyio rule "end montage = the
lead"). The lead is the face seen most in the chosen conversations; every montage shot is checked with OpenCV
YuNet + SFace (face identity) and shots of the lead come first. If the models are not available the montage
prefers one-person shots (one face) over crowds / empty frames."""
from __future__ import annotations

from pathlib import Path

import numpy as np

SFACE_URL = ("https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/"
             "face_recognition_sface_2021dec.onnx")
YUNET_URL = ("https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/"
             "face_detection_yunet_2023mar.onnx")
SAME_PERSON = 0.363          # OpenCV SFace cosine threshold for "same identity"
MIN_FACE_FRAC = 0.06         # a face narrower than 6% of the frame is a background extra, not the lead
_MODELS: dict = {}


def _model(name: str, url: str, models_dir: Path) -> Path:
    p = Path(models_dir) / name
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        import urllib.request
        urllib.request.urlretrieve(url, p)
    return p


def load(models_dir: Path):
    """(detector, recognizer) or None when OpenCV / the models are not available."""
    if "m" in _MODELS:
        return _MODELS["m"]
    try:
        import cv2
        det = cv2.FaceDetectorYN.create(str(_model("face_detection_yunet_2023mar.onnx", YUNET_URL, models_dir)),
                                        "", (640, 360), 0.6)
        rec = cv2.FaceRecognizerSF.create(str(_model("face_recognition_sface_2021dec.onnx", SFACE_URL, models_dir)), "")
        _MODELS["m"] = (det, rec)
    except Exception as ex:          # no network / old OpenCV: fall back to one-person shots
        print(f"lead face: identity models unavailable ({type(ex).__name__}); preferring one-person shots")
        _MODELS["m"] = None
    return _MODELS["m"]


def faces(frame_rgb: np.ndarray | None, models) -> list[dict]:
    """[{box: (x0,y0,x1,y1) relative, w: rel width, feat: SFace vector | None}] for one RGB frame."""
    if frame_rgb is None or models is None:
        return []
    import cv2
    det, rec = models
    img = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)
    h, w = img.shape[:2]
    det.setInputSize((w, h))
    _, rows = det.detect(img)
    out = []
    for r in rows if rows is not None else []:
        fw = float(r[2]) / w
        if fw < MIN_FACE_FRAC:
            continue
        try:
            feat = rec.feature(rec.alignCrop(img, r)).flatten()
            feat = feat / (np.linalg.norm(feat) or 1.0)
        except Exception:
            feat = None
        out.append({"box": (float(r[0]) / w, float(r[1]) / h, float(r[0] + r[2]) / w, float(r[1] + r[3]) / h),
                    "w": fw, "feat": feat})
    return out


def same(a, b) -> float:
    if a is None or b is None:
        return -1.0
    return float(np.dot(a, b))


def pick_lead(feats: list) -> np.ndarray | None:
    """The identity seen most often (ties: the first). feats = SFace vectors from conversation + montage-pool frames."""
    feats = [f for f in feats if f is not None]
    if not feats:
        return None
    best, best_n = None, 0
    for f in feats:
        n = sum(1 for g in feats if same(f, g) >= SAME_PERSON)
        if n > best_n:
            best, best_n = f, n
    group = [g for g in feats if same(best, g) >= SAME_PERSON]
    m = np.mean(group, axis=0)
    return m / (np.linalg.norm(m) or 1.0)


def shot_kind(fs: list[dict], lead) -> str:
    """"lead" (the lead is on screen), "single" (one other person), "other" (crowd / nobody / someone else)."""
    if lead is not None and any(same(f["feat"], lead) >= SAME_PERSON for f in fs):
        return "lead"
    if lead is None and len(fs) == 1:
        return "single"
    return "other"


RANK = {"lead": 0, "single": 1, "other": 2}
