"""Model-independent media insight layer (UMIL implementation).

Purpose: give ANY model - including text-only ones - enough time-coded,
evidence-stamped media understanding to make real editing decisions, without
claiming the model watched or listened to anything itself.

Design rules
------------
* Every observation carries: method, model/tool identity, and a confidence.
  Measured values ("luma 0.22 at 3.1s") are separated from estimates ("likely
  a reveal shot") and from creative suggestions.
* Two-level access: a small index (scenes/structure) plus queryable event rows.
  Nothing dumps a full-video JSON into a model's context.
* Deterministic local analysis first (perception, signal analysis, semantic
  masks); optional heavier models can be layered later behind the same rows.

Outputs (under an output directory):
  insight.json  - index: source identity, levels, counts, file map
  events.jsonl  - one bounded event per line, time-coded and provenance-stamped
  sheets/       - contact sheets for vision-capable callers
"""
import json
import math
from pathlib import Path

import numpy as np

from common import ROOT, asset, audio, digest, probe, read, save

VERSION = "insight-1"
CONF_MEASURED = 0.99
CONF_MODEL = 0.75


def stamp(method, confidence, model=None):
    return {"method": method, "model": model, "confidence": round(float(confidence), 3)}


def event(t0, t1, kind, value, provenance, evidence=None):
    return {"t0": round(float(t0), 3), "t1": round(float(t1), 3), "kind": kind,
            "value": value, "provenance": provenance, "evidence": evidence or {}}


def build(source, out, sample_hz=2.0, max_seconds=240):
    """Build the two-level representation for one source file."""
    import cv2 as cv
    out = Path(out)
    (out / "sheets").mkdir(parents=True, exist_ok=False)
    src = asset(source)
    info = probe(src, count=True)
    video = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    audio_streams = [s for s in info["streams"] if s["codec_type"] == "audio"]
    duration = float(info["format"]["duration"])
    rows = []

    # --- level 1: measured stream facts (no model involved) ---
    rows.append(event(0, duration, "stream", {
        "video": {k: video.get(k) for k in ("codec_name", "width", "height", "avg_frame_rate", "pix_fmt")} if video else None,
        "audio": [{k: s.get(k) for k in ("codec_name", "sample_rate", "channels")} for s in audio_streams],
        "duration_s": duration,
    }, stamp("ffprobe", CONF_MEASURED), {"sha256": digest(src)}))

    events = [rows[0]]
    if video:
        cap = cv.VideoCapture(str(src))
        fps = float(eval(video["avg_frame_rate"])) if "/" in str(video["avg_frame_rate"]) else 30.0
        total = int(cap.get(cv.CAP_PROP_FRAME_COUNT) or duration * fps)
        step = max(1, round(fps / sample_hz))
        frames = []
        for idx in range(0, min(total, round(max_seconds * fps)), step):
            cap.set(cv.CAP_PROP_POS_FRAMES, idx)
            ok, im = cap.read()
            if not ok:
                break
            frames.append((idx / fps, im))
        # --- level 2: measured visual statistics per sample ---
        prev = None
        for t, im in frames:
            small = cv.resize(im, (160, 90), interpolation=cv.INTER_AREA)
            gray = cv.cvtColor(small, cv.COLOR_BGR2GRAY).astype(np.float32) / 255
            motion = 0.0
            if prev is not None:
                motion = float(np.abs(gray - prev).mean())
            prev = gray
            b, g, r = small.mean(axis=(0, 1)) / 255
            events.append(event(t, t + 1 / sample_hz, "visual", {
                "luma": round(float(gray.mean()), 4),
                "color_bias": [round(float(r), 3), round(float(g), 3), round(float(b), 3)],
                "motion": round(motion, 4),
                "detail": round(float(cv.Laplacian(gray, cv.CV_32F).var()), 3),
            }, stamp("downsampled-frame-stats", CONF_MEASURED)))
        # --- cut candidates from measured frame change (deterministic) ---
        luma = np.array([e["value"]["luma"] for e in events if e["kind"] == "visual"])
        motion = np.array([e["value"]["motion"] for e in events if e["kind"] == "visual"])
        times = [e["t0"] for e in events if e["kind"] == "visual"]
        if len(times) > 4:
            thresh = float(np.percentile(motion, 90)) + 2.5 * float(np.std(motion))
            for i in np.argsort(-motion)[:12]:
                if motion[i] > thresh:
                    events.append(event(times[i], times[min(i + 1, len(times) - 1)], "cut_candidate",
                                        {"strength": round(float(motion[i]), 4),
                                         "luma_delta": round(float(luma[min(i + 1, len(luma) - 1)] - luma[i]), 4)},
                                        stamp("frame-difference", 0.8)))
        # --- semantic classes on a coarse grid (real model, CPU ONNX) ---
        try:
            import semantic
            if semantic.available():
                wanted = ["car", "person"]
                for t, im in frames[:: max(1, round(len(frames) / 24))]:
                    masks = {}
                    for cls in wanted:
                        try:
                            coverage = float(semantic.raw_mask(im, semantic.class_ids([cls])).mean())
                        except Exception:
                            coverage = None
                        if coverage:
                            masks[cls] = round(coverage, 4)
                    if masks:
                        events.append(event(t, t + 1 / sample_hz, "objects", masks,
                                            stamp("deeplabv3-mobilenet-voc-onnx", CONF_MODEL,
                                                  model="deeplabv3_plus_mobilenet")))
        except Exception as exc:
            events.append(event(0, 0, "analysis_gap", {"semantic": type(exc).__name__},
                                stamp("semantic-unavailable", 0.0)))
        cap.release()
        # --- contact sheet for vision-capable callers ---
        if frames:
            picks = frames[:: max(1, len(frames) // 12)][:12]
            tiles = []
            for t, im in picks:
                cell = cv.resize(im, (192, 108), interpolation=cv.INTER_AREA)
                cv.putText(cell, f"{t:.1f}s", (4, 100), 0, .4, (240, 230, 200), 1, cv.LINE_AA)
                tiles.append(cell)
            while len(tiles) < 12:
                tiles.append(np.zeros((108, 192, 3), np.uint8))
            sheet = np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, 12, 4)])
            cv.imwrite(str(out / "sheets" / "timeline.jpg"), sheet)

    # --- level 2: measured audio structure ---
    if audio_streams:
        wav = audio(src, 22050)
        mono = wav.mean(axis=1)
        sr = 22050
        hop = round(sr / sample_hz)
        rms = np.array([float(np.sqrt(np.mean(mono[i:i + hop] ** 2))) for i in range(0, len(mono) - hop, hop)])
        peak = float(np.percentile(rms, 95)) or 1.0
        for i, value in enumerate(rms):
            if value / peak > 0.02:
                events.append(event(i / sample_hz, (i + 1) / sample_hz, "audio_energy",
                                    {"rms_rel": round(value / peak, 3)},
                                    stamp("pcm-rms", CONF_MEASURED)))
        # musical structure via the existing rhythm analyzer
        try:
            from perception import rhythm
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
        "levels": ["stream_facts", "visual_stats", "cut_candidates", "objects", "audio_energy", "music_structure"],
        "counts": {kind: sum(1 for e in events if e["kind"] == kind) for kind in {e["kind"] for e in events}},
        "files": {"events": "events.jsonl", "sheets": "sheets/timeline.jpg"},
        "limits": {"sample_hz": sample_hz, "max_seconds": max_seconds,
                   "note": "measured rows are deterministic; object rows are model estimates; nothing here is a creative judgement"},
    }
    save(out / "insight.json", index)
    return index


def query(out, at=None, window=1.0, search=None, kind=None, limit=60):
    """Bounded retrieval from a built insight directory."""
    out = Path(out)
    index = read(out / "insight.json")
    rows = [json.loads(line) for line in (out / "events.jsonl").read_text("utf8").splitlines() if line]
    if at is not None:
        rows = [r for r in rows if r["t0"] <= at + window and r["t1"] >= at - window]
    if kind:
        rows = [r for r in rows if r["kind"] == kind]
    if search:
        token = search.casefold()
        rows = [r for r in rows if token in json.dumps(r["value"]).casefold()]
    rows = rows[:limit]
    return {"index": {k: index[k] for k in ("source", "duration_s", "counts")},
            "query": {"at": at, "window": window, "search": search, "kind": kind},
            "rows": rows,
            "truncated": len(rows) >= limit,
            "sheet": index["files"]["sheets"]}


def cut_candidates(out, top=8):
    out = Path(out)
    rows = [json.loads(line) for line in (out / "events.jsonl").read_text("utf8").splitlines()
            if '"cut_candidate"' in line]
    rows.sort(key=lambda r: -r["value"]["strength"])
    return rows[:top]
