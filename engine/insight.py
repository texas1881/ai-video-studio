"""Model-independent media insight layer (UMIL implementation).

Purpose: give ANY model - including text-only cloud agents - enough time-coded,
evidence-stamped media understanding to make real editing decisions, without
claiming the model watched or listened to anything itself.

Engineering notes (2026-12 review fixes)
---------------------------------------
* FPS comes from rational parsing (fractions.Fraction), never eval().
* Timing uses decoded presentation timestamps (CAP_PROP_POS_MSEC), so VFR
  sources keep their real time base instead of assuming CFR.
* Frames are streamed: at most a bounded set of thumbnails/tiles is retained,
  never the sampled frame list. Peak-adaptive second pass adds detail exactly
  where motion or cuts live instead of a fixed 2 Hz grid everywhere.
* Confidence is derived per observation (motion z-score, mask coverage
  stability, inlier ratios), not a constant per method.
* Every row carries provenance; measured values, model estimates and creative
  suggestions stay separate. Nothing here is a creative judgement.
"""
import json
import math
from fractions import Fraction
from pathlib import Path

import numpy as np

from common import ROOT, asset, audio, digest, probe, save

VERSION = "insight-3"
MAX_TILES = 12
MAX_SEMANTIC_SAMPLES = 24


def rational_fps(value, default=30.0):
    try:
        rate = float(Fraction(str(value)))
        return rate if 0 < rate <= 1000 else default
    except (ValueError, ZeroDivisionError, TypeError, OverflowError):
        return default


def stamp(method, confidence, model=None):
    return {"method": method, "model": model, "confidence": round(float(np.clip(confidence, 0, 1)), 3)}


def event(t0, t1, kind, value, provenance, evidence=None):
    return {"t0": round(float(t0), 3), "t1": round(float(t1), 3), "kind": kind,
            "value": value, "provenance": provenance, "evidence": evidence or {}}


def _pass_one(cap, base_step, limit):
    """Cheap luma/motion profile and peak locations at the base sampling rate."""
    profile = []
    idx = 0
    prev = None
    while idx < limit:
        cap.set(cv2_POS_FRAMES, idx)
        ok, im = cap.read()
        if not ok:
            break
        small = cv2_resize(im)
        gray = cv2_gray(small)
        motion = float(np.abs(gray - prev).mean()) if prev is not None else 0.0
        prev = gray
        profile.append((idx, cap.get(POS_MSEC) / 1000.0, float(gray.mean()), motion))
        idx += base_step
    return profile


# small helpers kept module-level so tests can monkeypatch cheaply
import cv2 as cv2_mod
cv2_POS_FRAMES = cv2_mod.CAP_PROP_POS_FRAMES
POS_MSEC = cv2_mod.CAP_PROP_POS_MSEC


def cv2_resize(im):
    return cv2_mod.resize(im, (160, 90), interpolation=cv2_mod.INTER_AREA)


def cv2_gray(small):
    return cv2_mod.cvtColor(small, cv2_mod.COLOR_BGR2GRAY).astype(np.float32) / 255


def _adaptive_indices(profile, base_step, limit, max_extra):
    """Base samples plus dense samples around motion peaks and cut candidates."""
    keep = {row[0] for row in profile}
    motions = np.array([row[3] for row in profile])
    if len(motions) > 4:
        spread = float(np.std(motions)) or 1e-6
        peaks = [row[0] for row in profile if row[3] > float(np.mean(motions)) + 1.8 * spread]
        for peak in peaks:
            for delta in (-base_step // 3, base_step // 3):
                idx = peak + delta
                if 0 <= idx < limit and idx not in keep:
                    keep.add(idx)
                    if len(keep) >= len(profile) + max_extra:
                        return sorted(keep)
    return sorted(keep)


def _camera_motion(prev_gray, gray, prev_pts):
    """Global translation/scale between samples; confidence from inliers."""
    orb = cv2_mod.ORB_create(nfeatures=400)
    kp2, des2 = orb.detectAndCompute((gray * 255).astype(np.uint8), None)
    if prev_pts is None or prev_pts[0] is None or des2 is None:
        kp1, des1 = orb.detectAndCompute((prev_gray * 255).astype(np.uint8), None)
        return (kp1, des1), None
    kp1, des1 = prev_pts
    if des1 is None:
        return (kp2, des2), None
    matcher = cv2_mod.BFMatcher(cv2_mod.NORM_HAMMING, crossCheck=True)
    matches = matcher.match(des1, des2)
    if len(matches) < 12:
        return (kp2, des2), None
    matches = sorted(matches, key=lambda m: m.distance)[:180]
    src = np.float32([kp1[m.queryIdx].pt for m in matches])
    dst = np.float32([kp2[m.trainIdx].pt for m in matches])
    matrix, inliers = cv2_mod.estimateAffinePartial2D(src, dst, method=cv2_mod.RANSAC)
    if matrix is None or inliers is None:
        return (kp2, des2), None
    ratio = float(inliers.mean())
    dx = float(matrix[0, 2]) / 160
    dy = float(matrix[1, 2]) / 90
    scale = float(math.hypot(matrix[0, 0], matrix[1, 0]))
    return (kp2, des2), {"dx": round(dx, 4), "dy": round(dy, 4), "scale": round(scale, 4),
                         "inliers": round(ratio, 3)}


def _semantic_rows(im, t, prev_cover, wanted):
    try:
        import semantic
        if not semantic.available():
            return []
    except Exception:
        return []
    rows = []
    for cls in wanted:
        try:
            coverage = float(semantic.raw_mask(im, semantic.class_ids([cls])).mean())
        except Exception:
            continue
        if coverage <= 0.0005:
            prev_cover[cls] = None
            continue
        if prev_cover.get(cls) is None:
            confidence = 0.6
        else:
            confidence = float(np.clip(0.95 - 4.0 * abs(coverage - prev_cover[cls]), 0.2, 0.95))
        prev_cover[cls] = coverage
        rows.append(event(t, t, "objects", {cls: round(coverage, 4)},
                          stamp("deeplabv3-mobilenet-voc-onnx", confidence, model="deeplabv3_plus_mobilenet")))
    return rows


def _scene_rows(visual_rows):
    """Aggregate stable stretches of visual rows into bounded scene records."""
    scenes = []
    current = None
    for row in visual_rows:
        value = row["value"]
        if (current is None or row["t0"] - current["t1"] > 0.75 or
                abs(value["luma"] - current["luma"]) > 0.16 or
                abs(value["motion"] - current["motion"]) > 0.06):
            if current:
                scenes.append(current)
            current = {"t0": row["t0"], "t1": row["t1"], "luma": value["luma"],
                       "motion": value["motion"], "samples": 1}
        else:
            current["t1"] = row["t1"]
            current["samples"] += 1
            for field in ("luma", "motion"):
                current[field] += (value[field] - current[field]) / current["samples"]
    if current:
        scenes.append(current)
    out = []
    for scene in scenes:
        if scene["samples"] < 2:
            continue
        out.append(event(scene["t0"], scene["t1"], "scene", {
            "mean_luma": round(float(scene["luma"]), 4),
            "mean_motion": round(float(scene["motion"]), 4),
            "samples": scene["samples"],
        }, stamp("stable-stretch-aggregation", 0.8)))
    return out


def _text_rows(im, t, ocr):
    """On-screen text evidence (OCR). Model output: text + engine confidence."""
    try:
        result, _ = ocr(im)
    except Exception:
        return []
    rows = []
    for line in (result or [])[:8]:
        box, text, confidence = line[0], line[1], float(line[2])
        if not str(text).strip() or not 0.35 <= confidence <= 1:
            continue
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        rows.append(event(t, t, "text", {
            "text": str(text), "requires_visual_review": True,
            "box_norm": [round(min(xs)/im.shape[1],3), round(min(ys)/im.shape[0],3),
                                            round(max(xs)/im.shape[1],3), round(max(ys)/im.shape[0],3)]},
            stamp("rapidocr-onnxruntime", confidence, model="rapidocr-onnxruntime-1.4.4")))
    return rows


def build(source, out, sample_hz=2.0, max_seconds=240, objects=("car", "person"), ocr_every=0):
    """Build the two-level representation for one source file (streaming)."""
    if not (0.1 <= sample_hz <= 30 and 0 < max_seconds <= 3600
            and type(ocr_every) is int and ocr_every >= 0):
        raise ValueError("invalid sampling bounds")
    out = Path(out)
    (out / "sheets").mkdir(parents=True, exist_ok=False)
    src = asset(source)
    info = probe(src)
    video = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    audio_streams = [s for s in info["streams"] if s["codec_type"] == "audio"]
    duration = float(info["format"]["duration"])
    events = [event(0, duration, "stream", {
        "video": {k: video.get(k) for k in ("codec_name", "width", "height", "avg_frame_rate", "pix_fmt")} if video else None,
        "audio": [{k: s.get(k) for k in ("codec_name", "sample_rate", "channels")} for s in audio_streams],
        "duration_s": duration,
    }, stamp("ffprobe", 0.99), {"sha256": digest(src)})]

    ocr = None
    if video and ocr_every:
        try:
            from rapidocr_onnxruntime import RapidOCR
            ocr = RapidOCR()
        except Exception as exc:
            events.append(event(0, 0, "analysis_gap", {"ocr": type(exc).__name__},
                                stamp("ocr-unavailable", 0)))
    text_rows = []
    visual_rows, object_rows, camera_rows, tiles = [], [], [], []
    if video:
        cap = cv2_mod.VideoCapture(str(src))
        fps = rational_fps(video.get("avg_frame_rate"))
        total = int(cap.get(cv2_mod.CAP_PROP_FRAME_COUNT) or duration * fps)
        limit = min(total, round(max_seconds * fps))
        base_step = max(1, round(fps / sample_hz))
        profile = _pass_one(cap, base_step, limit)
        indices = _adaptive_indices(profile, base_step, limit, max_extra=2 * len(profile))
        prev_gray = None
        prev_pts = None
        prev_cover = {}
        for seq, idx in enumerate(indices):
            cap.set(cv2_POS_FRAMES, idx)
            ok, im = cap.read()
            if not ok:
                continue
            t = cap.get(POS_MSEC) / 1000.0  # real presentation time (VFR-safe)
            small = cv2_resize(im)
            gray = cv2_gray(small)
            motion = float(np.abs(gray - prev_gray).mean()) if prev_gray is not None else 0.0
            b, g, r = small.mean(axis=(0, 1)) / 255
            visual_rows.append(event(t, t + 1 / sample_hz, "visual", {
                "luma": round(float(gray.mean()), 4),
                "color_bias": [round(float(r), 3), round(float(g), 3), round(float(b), 3)],
                "motion": round(motion, 4),
                "detail": round(float(cv2_mod.Laplacian(gray, cv2_mod.CV_32F).var()), 3),
            }, stamp("downsampled-frame-stats", 0.99)))
            if prev_gray is not None:
                prev_pts, cam = _camera_motion(prev_gray, gray, prev_pts)
                if cam:
                    camera_rows.append(event(t, t, "camera_motion", cam,
                                             stamp("orb-affine-ransac", 0.4 + 0.5 * cam["inliers"])))
            else:
                prev_pts, _ = _camera_motion(gray, gray, None)
            prev_gray = gray
            if seq % max(1, math.ceil(len(indices) / MAX_SEMANTIC_SAMPLES)) == 0:
                object_rows.extend(_semantic_rows(im, t, prev_cover, objects))
            if ocr is not None and seq % ocr_every == 0 and seq // ocr_every < MAX_SEMANTIC_SAMPLES:
                text_rows.extend(_text_rows(im, t, ocr))
            if len(tiles) < MAX_TILES:
                cell = cv2_mod.resize(im, (192, 108), interpolation=cv2_mod.INTER_AREA)
                cv2_mod.putText(cell, f"{t:.1f}s", (4, 100), 0, .4, (240, 230, 200), 1, cv2_mod.LINE_AA)
                tiles.append(cell)
        cap.release()

        # cut candidates: confidence derived from the motion z-score
        motions = np.array([r["value"]["motion"] for r in visual_rows])
        if len(motions) > 4:
            spread = float(np.std(motions)) or 1e-6
            for i in np.argsort(-motions)[:12]:
                z = (motions[i] - float(np.mean(motions))) / spread
                if z > 1.8:
                    row = visual_rows[i]
                    events.append(event(row["t0"], row["t1"], "cut_candidate",
                                        {"strength": round(float(motions[i]), 4), "z": round(float(z), 2)},
                                        stamp("frame-difference", float(np.clip(0.35 + 0.12 * z, 0.35, 0.92)))))
        events.extend(_scene_rows(visual_rows))
        if tiles:
            while len(tiles) < 4:
                tiles.append(np.zeros((108, 192, 3), np.uint8))
            sheet = np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, len(tiles) - len(tiles) % 4 or 4, 4)])
            cv2_mod.imwrite(str(out / "sheets" / "timeline.jpg"), sheet)

    events.extend(visual_rows)
    events.extend(object_rows)
    events.extend(camera_rows)
    events.extend(text_rows)

    if audio_streams:
        wav = audio(src, 22050, length=max_seconds)
        mono = wav.mean(axis=1)
        sr = 22050
        hop = round(sr / sample_hz)
        rms = np.array([float(np.sqrt(np.mean(mono[i:i + hop] ** 2))) for i in range(0, len(mono), hop)])
        peak = (float(np.percentile(rms, 95)) if rms.size else 0) or 1.0
        for i, value in enumerate(rms):
            if value / peak > 0.02:
                events.append(event(i * hop / sr, min(len(mono), (i + 1) * hop) / sr, "audio_energy",
                                    {"rms_rel": round(value / peak, 3)}, stamp("pcm-rms", 0.99)))
        try:
            from perception import rhythm
            if duration > max_seconds:
                raise ValueError("rhythm would exceed analysis window")
            music = rhythm(src)
            events.append(event(0, duration, "music_structure", {
                "bpm": music["bpm"],
                "downbeat_candidates_s": [round(t, 3) for t in music["downbeat_candidates_4_4"][:16]],
                "structure_candidates": [{"s": round(b["s"], 3), "event": b["candidate"]}
                                         for b in music["beats"] if b.get("candidate")][:12],
            }, stamp("librosa-onset-tempo", 0.7, model="librosa-1.0")))
        except Exception as exc:
            events.append(event(0, 0, "analysis_gap", {"music": type(exc).__name__},
                                stamp("rhythm-unavailable", 0.0)))

    with (out / "events.jsonl").open("w", encoding="utf8") as f:
        for row in sorted(events, key=lambda e: (e["t0"], e["kind"])):
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    index = {
        "version": VERSION,
        "source": src.relative_to(ROOT).as_posix(),
        "sha256": digest(src),
        "duration_s": duration,
        "levels": ["stream_facts", "visual_stats", "camera_motion", "cut_candidates", "scene",
                   "objects", "text", "audio_energy", "music_structure"],
        "counts": {kind: sum(1 for e in events if e["kind"] == kind) for kind in {e["kind"] for e in events}},
        "sampling": {"base_hz": sample_hz, "adaptive": True, "ocr_every": ocr_every,
                     "note": "peak regions sampled denser than calm regions; timing from presentation timestamps"},
        "files": {"events": "events.jsonl", "sheets": "sheets/timeline.jpg"},
        "limits": {"max_seconds": max_seconds,
                   "note": "measured rows are deterministic; object/camera rows are model estimates; nothing here is a creative judgement"},
    }
    save(out / "insight.json", index)
    return index


def query(out, at=None, window=1.0, search=None, kind=None, limit=60):
    """Bounded retrieval from a built insight directory."""
    out = Path(out)
    index = json.loads((out / "insight.json").read_text("utf-8-sig"))
    if (type(limit) is not int or not 1 <= limit <= 500 or
            any(not math.isfinite(x) or x < 0 for x in (window, at) if x is not None)):
        raise ValueError("invalid query bounds")
    rows = []
    with (out / "events.jsonl").open(encoding="utf8") as stream:
        for line in stream:
            r = json.loads(line)
            if at is not None and (r["t0"] > at + window or r["t1"] < at - window):
                continue
            if kind and r["kind"] != kind:
                continue
            if search and search.casefold() not in json.dumps(r["value"], ensure_ascii=False).casefold():
                continue
            rows.append(r)
            if len(rows) > limit:
                break
    return {"index": {k: index[k] for k in ("source", "duration_s", "counts")},
            "query": {"at": at, "window": window, "search": search, "kind": kind},
            "rows": rows[:limit],
            "truncated": len(rows) > limit,
            "sheet": index["files"]["sheets"]}


def cut_candidates(out, top=8):
    out = Path(out)
    rows = [json.loads(line) for line in (out / "events.jsonl").read_text("utf8").splitlines()
            if '"cut_candidate"' in line]
    rows.sort(key=lambda r: -r["value"]["strength"])
    return rows[:top]
