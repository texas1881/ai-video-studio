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
`undo` reverses the last edit; replay its op to redo. `diff` compares clips.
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
    if seconds(fps) <= 0:
        raise ValueError("invalid frame rate")
    return (seconds(time_s) * seconds(fps)) // 1


def time_of(frame, fps):
    return Fraction(frame, 1) / seconds(fps)


def migrate(plan):
    """v1 proposal JSON -> IR. The input is never modified."""
    if "schema" in plan:
        if plan["schema"] != SCHEMA:
            raise ValueError("unknown timeline schema")
        return copy.deepcopy(plan)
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
        "fps": str(seconds(fps)),
        "music_id": audio_clips[0]["id"] if doc.get("music") else None,
        "original_ids": [row["id"] for row in [*doc.get("clips", []), *doc.get("titles", []),
                         *doc.get("stems", []), doc.get("music") or {}] if "id" in row],
        "fields": list(doc),
        "frames": total,
        "tracks": tracks,
        "nested": [],
        "unrendered": [],
        "ops": [],
        "meta": {k:v for k,v in doc.items() if k not in
                 ("clips","music","stems","titles","frames","fps")},
    }
    return ir


def flatten(ir):
    """IR -> v1 plan for the existing renderer, with an explicit warnings list."""
    if ir.get("schema") != SCHEMA:
        raise ValueError("Expected " + SCHEMA)
    fps_value = Fraction(ir["fps"])
    if fps_value <= 0:
        raise ValueError("invalid frame rate")
    warnings = ["fractional fps converted to float for v1"] if fps_value.denominator != 1 else []
    tracks = copy.deepcopy(ir["tracks"])
    def export(clip):
        return {k:v for k,v in clip.items() if k != "id" or v in ir.get("original_ids", [])}
    if len(tracks) > MAX_TRACKS:
        raise ValueError("Too many tracks")
    if any(t["kind"] not in ("video","graphics","overlay","adjustment","audio") for t in tracks):
        raise ValueError("unsupported track kind")
    video_tracks = [t for t in tracks if t["kind"] == "video"]
    if len(video_tracks) > 1:
        warnings.append(f"{len(video_tracks)-1} extra video track(s) are not composited by the renderer")
    plan = {"width": 0, "height": 0, "fps": int(fps_value) if fps_value.denominator == 1 else float(fps_value),
            "frames": ir["frames"], "clips": [], "titles": [], "stems": []}
    main = video_tracks[0] if video_tracks else {"clips": []}
    for clip in main["clips"]:
        entry = export(clip)
        if "at" in clip:
            warnings.append("v1 plays video sequentially; explicit placement needs composition")
        plan["clips"].append(entry)
    if plan["clips"]:
        plan["width"] = plan["clips"][0].get("width") or 1080
        plan["height"] = plan["clips"][0].get("height") or 1920
    for track in tracks:
        if track.get("offset_frames"):
            warnings.append(f"{track['id']}: offset requires composition")
            continue
        if track["kind"] == "audio":
            for clip in track["clips"]:
                if clip["id"] == ir.get("music_id"):
                    plan["music"] = export(clip)
                else:
                    plan["stems"].append(export(clip))
        elif track["kind"] == "graphics":
            plan["titles"].extend(export(clip) for clip in track["clips"])
        elif track["kind"] == "adjustment":
            for clip in track["clips"]:
                lo, hi = frame_at(clip["start"], ir["fps"]), frame_at(clip["end"], ir["fps"])
                hit = False
                cursor = 0
                for target in plan["clips"]:
                    start = frame_at(target["at"], ir["fps"]) if "at" in target else cursor
                    cursor = start + target["frames"]
                    if lo < cursor and hi > start:
                        if lo > start or hi < cursor:
                            warnings.append("partial adjustment needs a clip split")
                            continue
                        for key in ("color", "grade", "camera"):
                            if key in clip:
                                target[key] = copy.deepcopy(clip[key])
                        hit = True
                if not hit:
                    warnings.append(f"adjustment {clip.get('id')} intersects no video clip")
        elif track["kind"] == "overlay":
            warnings.append(f"overlay track {track['id']}: composite manually (renderer has no file-overlay stage)")
    if ir.get("nested"):
        warnings.append(f"{len(ir['nested'])} nested sequence(s) require expand() before flatten()")
    for field in ("stems", "titles"):
        if not plan[field] and field not in ir.get("fields", []):
            del plan[field]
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
    for ref in pending:
        target = (ROOT / ref["ref"]).resolve()
        if not target.is_relative_to(ROOT):
            raise ValueError("nested reference escaped the workspace")
        key = str(target)
        if key in seen:
            raise ValueError("Nested sequence cycle detected")
        child = migrate(json.loads(target.read_text("utf-8-sig")))
        child = expand_nested(child, tuple(seen) + (key,), depth + 1)
        if seconds(child["fps"]) != seconds(result["fps"]):
            raise ValueError("nested rate conversion required")
        offset = frame_at(ref.get("offset", 0), result["fps"])
        if offset < 0 or len(result["tracks"]) + len(child["tracks"]) > MAX_TRACKS:
            raise ValueError("invalid nested placement or track count")
        for track in child["tracks"]:
            track["id"] = f"{ref['id']}:{track['id']}"
            if any(t["id"] == track["id"] for t in result["tracks"]):
                raise ValueError("duplicate nested track")
            track["offset_frames"] = offset + track.get("offset_frames", 0)
            result["tracks"].append(track)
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
    record = {"op": copy.deepcopy(op), "before": None, "frames": out["frames"]}
    old_length = sum(c["frames"] for c in track["clips"]) if track["kind"] == "video" else None
    if op["op"] == "remove":
        if clip is None:
            raise ValueError("Unknown clip")
        record["before"] = copy.deepcopy(clip)
        record["index"] = track["clips"].index(clip)
        track["clips"].remove(clip)
    elif op["op"] == "insert":
        entry = copy.deepcopy(op["clip"])
        entry.setdefault("id", f"op-{len(out['ops'])}")
        if any(c["id"] == entry["id"] for c in track["clips"]):
            raise ValueError("duplicate clip id")
        record["after_id"] = entry["id"]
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
    if old_length is not None:
        if any(type(c.get("frames")) is not int or c["frames"] <= 0 for c in track["clips"]):
            raise ValueError("positive frame counts required")
        if track["id"] == "V1":
            out["frames"] += sum(c["frames"] for c in track["clips"]) - old_length
    out.setdefault("ops", []).append(copy.deepcopy(record))
    return out, record


def undo(ir):
    """Reverse the last operation; returns (new_ir, record)."""
    if not ir.get("ops"):
        raise ValueError("Nothing to undo")
    out = copy.deepcopy(ir)
    record = out["ops"].pop()
    out["frames"] = record["frames"]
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
            track["clips"].insert(record["index"],before)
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
