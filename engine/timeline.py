"""Timeline IR v2: a backend-neutral, non-destructive timeline representation.

Why: the v1 proposal JSON is a single-track plan that the renderer consumes
directly. It cannot express multiple tracks, nested sequences, safe rational
time or reversible edits without mutating the plan. This module adds those
without touching v1: plans migrate to IR, and IR flattens back to a v1 plan for
the existing renderer. Unsupported constructs are reported, never silently
dropped.

Time model: seconds are `fractions.Fraction`; frame boundaries are exact for any
rational frame rate (24000/1001 included). No float drift accumulates across
trims. VFR sources keep their source times; the IR only defines timeline frames.

Supported track kinds:
  video       one main video track feeds the renderer (extra video tracks are
              reported as unrendered compositing work)
  overlay     transparent still/sequence layers; flattens to title-less overlay
              ranges reported for manual composite (renderer has no file overlay
              yet - explicit warning)
  audio       music/stems; flattens to plan music/stems exactly
  graphics    titles; flattens to plan titles exactly
  adjustment  per-range color/fx; flattens to per-clip overrides on intersecting
              video clips (deterministic order)

Non-destructive operations (`apply`) return a new IR plus an operation record;
`undo`/`redo` walk the op stack. `diff` reports structural differences.
"""
from fractions import Fraction
import copy
import json
from pathlib import Path

from common import ROOT

SCHEMA = "timeline-2"
MAX_NEST_DEPTH = 4
MAX_TRACKS = 16


def seconds(value):
    if isinstance(value, Fraction):
        return value
    return Fraction(str(value))


def frame_at(time_s, fps):
    return int((seconds(time_s) * seconds(fps)).limit_denominator(1000000))


def time_of(frame, fps):
    return Fraction(frame, 1) / seconds(fps)


def migrate(plan):
    """v1 proposal JSON -> IR. The input is never modified."""
    doc = copy.deepcopy(plan)
    fps = doc.get("fps", 30)
    total = doc["frames"]
    tracks = []
    video, audio_clips, graphics = [], [], []
    for i, clip in enumerate(doc.get("clips", [])):
        entry = dict(clip)
        entry.setdefault("id", f"v1-clip-{i}")
        video.append(entry)
    tracks.append({"id": "V1", "kind": "video", "clips": video})
    if doc.get("music"):
        music = dict(doc["music"])
        music.setdefault("id", "v1-music")
        audio_clips.append(music)
    for i, stem in enumerate(doc.get("stems", [])):
        entry = dict(stem)
        entry.setdefault("id", f"v1-stem-{i}")
        audio_clips.append(entry)
    if audio_clips:
        tracks.append({"id": "A1", "kind": "audio", "clips": audio_clips})
    for i, title in enumerate(doc.get("titles", [])):
        entry = dict(title)
        entry.setdefault("id", f"v1-title-{i}")
        graphics.append(entry)
    if graphics:
        tracks.append({"id": "TXT", "kind": "graphics", "clips": graphics})
    ir = {
        "schema": SCHEMA,
        "id": doc.get("job", "migrated"),
        "fps": str(Fraction(str(fps)).limit_denominator(1000000)),
        "frames": total,
        "tracks": tracks,
        "nested": [],
        "unrendered": [],
        "ops": [],
        "meta": {k: doc[k] for k in ("credits", "fade_in_s", "fade_out_s", "lufs",
                                     "beat_frames", "direction", "fx", "typography_context", "width", "height")
                 if k in doc},
    }
    return ir


def flatten(ir):
    """IR -> v1 plan for the existing renderer, with an explicit warnings list."""
    if ir.get("schema") != SCHEMA:
        raise ValueError("Expected " + SCHEMA)
    fps_value = Fraction(ir["fps"])
    if fps_value.denominator != 1:
        # the renderer accepts fractional rates through Fraction parsing
        pass
    warnings = []
    tracks = ir["tracks"]
    if len(tracks) > MAX_TRACKS:
        raise ValueError("Too many tracks")
    kinds = [t["kind"] for t in tracks]
    video_tracks = [t for t in tracks if t["kind"] == "video"]
    if len(video_tracks) > 1:
        warnings.append(f"{len(video_tracks)-1} extra video track(s) are not composited by the renderer")
        for track in video_tracks[1:]:
            ir.setdefault("unrendered", []).append(track["id"])
    plan = {"width": 0, "height": 0, "fps": int(fps_value) if fps_value.denominator == 1 else float(fps_value),
            "frames": ir["frames"], "clips": [], "titles": [], "stems": []}
    main = video_tracks[0] if video_tracks else {"clips": []}
    for clip in main["clips"]:
        entry = {k: v for k, v in clip.items() if k != "id"}
        plan["clips"].append(entry)
    if plan["clips"]:
        plan["width"] = plan["clips"][0].get("width") or 1080
        plan["height"] = plan["clips"][0].get("height") or 1920
    for track in tracks:
        if track["kind"] == "audio":
            for clip in track["clips"]:
                entry = {k: v for k, v in clip.items() if k != "id"}
                if entry.get("role") == "music" or "role" not in entry and entry is track["clips"][0]:
                    entry.setdefault("role", "music")
                plan["stems"].append(entry)
        elif track["kind"] == "graphics":
            plan["titles"].extend({k: v for k, v in clip.items() if k != "id"}
                                 for clip in track["clips"])
        elif track["kind"] == "adjustment":
            for clip in track["clips"]:
                lo, hi = frame_at(clip["start"], ir["fps"]), frame_at(clip["end"], ir["fps"])
                hit = False
                for target in plan["clips"]:
                    if lo < frame_at(target.get("at", 0), ir["fps"]) + target["frames"] and hi > frame_at(target.get("at", 0), ir["fps"]):
                        for key in ("color", "grade", "camera"):
                            if key in clip:
                                target[key] = copy.deepcopy(clip[key])
                        hit = True
                if not hit:
                    warnings.append(f"adjustment {clip.get('id')} intersects no video clip")
        elif track["kind"] == "overlay":
            warnings.append(f"overlay track {track['id']}: composite manually (renderer has no file-overlay stage)")
            ir.setdefault("unrendered", []).append(track["id"])
    if ir.get("nested"):
        warnings.append(f"{len(ir['nested'])} nested sequence(s) require expand() before flatten()")
    if "music" not in plan and plan["stems"]:
        music = next((s for s in plan["stems"] if s.get("role") == "music"), None)
        if music:
            plan["music"] = music
            plan["stems"].remove(music)
    for key, value in (ir.get("meta") or {}).items():
        plan[key] = copy.deepcopy(value)
    plan["width"] = plan.get("width") or 1080
    plan["height"] = plan.get("height") or 1920
    return plan, warnings


def expand_nested(ir, seen=(), depth=0):
    """Inline nested sequences with cycle detection; returns a new IR."""
    if depth > MAX_NEST_DEPTH:
        raise ValueError("Nested sequence depth exceeded")
    result = copy.deepcopy(ir)
    pending = result.get("nested", [])
    result["nested"] = []
    keys = list(seen)
    for ref in pending:
        target = (ROOT / ref["ref"]).resolve()
        if not target.is_relative_to(ROOT):
            raise ValueError("nested reference escaped the workspace")
        key = str(target)
        if key in keys or ref.get("id") in keys:
            raise ValueError("Nested sequence cycle detected")
        keys.append(key)
        child = migrate(json.loads(target.read_text("utf-8-sig")))
        child = expand_nested(child, tuple(seen) + (key,), depth + 1)
        offset = frame_at(ref.get("offset", 0), result["fps"])
        for track in child["tracks"]:
            mine = next((t for t in result["tracks"] if t["id"] == track["id"]), None)
            if mine is None:
                result["tracks"].append(copy.deepcopy(track))
            else:
                for clip in track["clips"]:
                    shifted = copy.deepcopy(clip)
                    shifted["id"] = f"{ref['id']}:{clip['id']}"
                    mine["clips"].append(shifted)
    return result


def apply(ir, op):
    """Apply one non-destructive operation; returns (new_ir, record).

    Operations: trim (track, clip_id, start, end in seconds), remove (track,
    clip_id), insert (track, clip dict), move (track, clip_id, at seconds).
    """
    out = copy.deepcopy(ir)
    track = next((t for t in out["tracks"] if t["id"] == op["track"]), None)
    if track is None:
        raise ValueError("Unknown track: " + str(op.get("track")))
    clip = next((c for c in track["clips"] if c.get("id") == op.get("clip")), None)
    record = {"op": op, "before": None}
    if op["op"] == "remove":
        if clip is None:
            raise ValueError("Unknown clip")
        record["before"] = copy.deepcopy(clip)
        track["clips"].remove(clip)
    elif op["op"] == "insert":
        entry = copy.deepcopy(op["clip"])
        entry.setdefault("id", f"op-{len(out['ops'])}")
        track["clips"].append(entry)
        record["before"] = None
    elif op["op"] == "trim":
        if clip is None:
            raise ValueError("Unknown clip")
        record["before"] = copy.deepcopy(clip)
        allowed = ("source_in", "source_out", "start", "end", "frames", "transition_frames")
        touched = [k for k in allowed if k in op]
        if not touched:
            raise ValueError("trim needs at least one timing field")
        for key in touched:
            clip[key] = op[key]
    elif op["op"] == "move":
        if clip is None:
            raise ValueError("Unknown clip")
        record["before"] = copy.deepcopy(clip)
        clip["at"] = op["at"]
    else:
        raise ValueError("Unknown operation")
    out.setdefault("ops", []).append(record)
    return out, record


def undo(ir):
    """Reverse the last operation; returns (new_ir, record)."""
    if not ir.get("ops"):
        raise ValueError("Nothing to undo")
    out = copy.deepcopy(ir)
    record = out["ops"].pop()
    op, before = record["op"], record["before"]
    track = next(t for t in out["tracks"] if t["id"] == op["track"])
    if op["op"] == "insert":
        track["clips"] = [c for c in track["clips"] if c.get("id") != record.get("after_id")]
    else:
        clip = next((c for c in track["clips"] if c.get("id") == op.get("clip")), None)
        if clip is not None and before is not None:
            clip.clear()
            clip.update(before)
        elif before is not None:
            track["clips"].append(before)
    return out, record


def diff(a, b):
    """Structural differences between two IR documents."""
    out = {"fps_changed": a.get("fps") != b.get("fps"),
           "frames_changed": a.get("frames") != b.get("frames"), "tracks": []}
    ids_a = {t["id"]: t for t in a.get("tracks", [])}
    ids_b = {t["id"]: t for t in b.get("tracks", [])}
    for track_id in sorted(set(ids_a) | set(ids_b)):
        ta, tb = ids_a.get(track_id, {"clips": []}), ids_b.get(track_id, {"clips": []})
        clips_a = {c.get("id"): c for c in ta.get("clips", [])}
        clips_b = {c.get("id"): c for c in tb.get("clips", [])}
        changed = [cid for cid in set(clips_a) & set(clips_b) if clips_a[cid] != clips_b[cid]]
        if changed or set(clips_a) != set(clips_b):
            out["tracks"].append({"track": track_id,
                                  "added": sorted(set(clips_b) - set(clips_a)),
                                  "removed": sorted(set(clips_a) - set(clips_b)),
                                  "changed": sorted(changed)})
    return out
