"""ONNX semantic matte (DeepLabV3-Plus-MobileNet, VOC classes).

This is real per-pixel class segmentation, unlike `TemporalMatte`'s luminance/ROI
heuristic. It is still not depth estimation: it answers "which pixels are class X",
not "what is closer to camera". Model and weights are local (tools/deeplab), loaded
once, and never sent anywhere. Output is a float mask with temporal smoothing and a
confidence metric so unstable masks surface for review instead of silent trust.
"""
from functools import lru_cache
import json
from pathlib import Path

import cv2 as cv
import numpy as np

from common import ROOT

MODEL = ROOT / "tools/deeplab/deeplabv3_plus_mobilenet.onnx"
WEIGHTS = ROOT / "tools/deeplab/deeplabv3_plus_mobilenet.data"
LABELS = ROOT / "tools/deeplab/labels.txt"
SIZE = 520  # model's fixed input grid

@lru_cache(maxsize=1)
def _voc():
    if not LABELS.is_file():
        raise RuntimeError("tools/deeplab/labels.txt is missing")
    with LABELS.open() as f:
        return {name.strip(): i for i, name in enumerate(f) if name.strip()}


def available():
    return MODEL.is_file() and WEIGHTS.is_file()


@lru_cache(maxsize=1)
def session():
    import onnxruntime as ort
    if not available():
        raise RuntimeError("tools/deeplab model is missing")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    return ort.InferenceSession(str(MODEL), options, providers=["CPUExecutionProvider"])


def class_ids(classes):
    ids = []
    for name in classes:
        key = str(name).strip().lower()
        if key.isdecimal():
            value = int(key)
        elif key in _voc():
            value = _voc()[key]
        else:
            raise ValueError(f"Unknown semantic class: {name}")
        if value == 0:
            raise ValueError("BACKGROUND cannot be an occluder")
        if value not in ids:
            ids.append(value)
    if not ids or len(ids) > 8:
        raise ValueError("Choose 1..8 semantic classes")
    return ids


def labels(ids):
    names = list(_voc())
    return [names[i] for i in ids]


def raw_mask(frame, ids):
    """One frame -> float 0..1 mask of the requested classes at frame size."""
    h, w = frame.shape[:2]
    scale = SIZE / max(w, h)
    small = cv.resize(frame, (round(w * scale), round(h * scale)), interpolation=cv.INTER_AREA)
    ph, pw = small.shape[:2]
    top = (SIZE - ph) // 2
    left = (SIZE - pw) // 2
    padded = cv.copyMakeBorder(small, top, SIZE - ph - top, left, SIZE - pw - left,
                               cv.BORDER_CONSTANT, value=(0, 0, 0))
    blob = cv.dnn.blobFromImage(padded, 1 / 255.0, swapRB=True)
    out = session().run(None, {"image": blob})[0][0]
    if out.shape != (SIZE, SIZE):
        raise ValueError(f"Unexpected segmentation output {out.shape}")
    grid = out[top:top + ph, left:left + pw]
    mask = np.isin(grid, ids).astype(np.float32)
    if mask.shape != (h, w):
        mask = cv.resize(mask, (w, h), interpolation=cv.INTER_LINEAR)
    return np.clip(mask, 0.0, 1.0)


class SemanticMatte:
    """EMA-stabilised semantic matte with a flicker confidence metric."""

    def __init__(self, classes, feather=0.02, strength=1.0, decay=0.72):
        self.ids = class_ids(classes)
        self.feather = float(feather)
        self.strength = float(strength)
        self.decay = float(decay)
        self.prev = None
        self.confidences = []
        self.low = 0
        self.frames = 0

    def update(self, frame):
        raw = raw_mask(frame, self.ids)
        if self.prev is None:
            smooth = raw
            delta = 0.0
        else:
            delta = float(np.abs(raw - self.prev).mean())
            smooth = self.decay * self.prev + (1 - self.decay) * raw
        confidence = float(np.clip(1.0 - delta * 3.2, 0.0, 1.0))
        self.confidences.append(confidence)
        if confidence < 0.5:
            self.low += 1
        self.frames += 1
        self.prev = smooth
        if self.feather > 0:
            smooth = cv.GaussianBlur(smooth, (0, 0), max(1.0, min(frame.shape[:2]) * self.feather))
        return np.clip(smooth * self.strength, 0.0, 1.0)

    def stats(self):
        active = self.confidences
        return {
            "semantic_updates": self.frames,
            "semantic_classes": labels(self.ids),
            "semantic_confidence": round(float(np.mean(active)), 3) if active else None,
            "semantic_min_confidence": round(float(np.min(active)), 3) if active else None,
            "semantic_low_confidence_frames": self.low,
            "semantic_is_depth_estimation": False,
            "model": MODEL.name,
            "model_sha256": __import__("common").digest(MODEL),
        }
