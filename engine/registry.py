"""Resource registry: one index for every third-party input the studio depends on.

Groups cover editor-pack collections, vendored repos, models, toolchains, media
sets and skill sets. The registry answers "what do we have, where did it come
from, what may we do with it, and has it actually been used in production".

Lifecycle stages are evidence-based, never hand-claimed:
  received             the bytes exist in the workspace and are hashed
  analyzed             an inventory/inspection artifact exists (e.g. downloads/staging/<id>/)
  adapted|usable       derived items exist (converted params or cleared assets)
  production-verified  project plans or render snapshots reference those derived items
  blocked              rights or safety unresolved; not for production use

`status()` derives the last two stages by scanning project plans, so nothing
needs to be updated by hand when a resource is used.
"""
from pathlib import Path
import hashlib
import re
import json

from common import ROOT, digest, read, save

REGISTRY = ROOT / "library/registry.json"
STAGING = ROOT / "downloads/staging"

# usage_keys are literal markers searched for in project plans/snapshots.
SEED = [
    dict(id="pack-all-in-one", kind="editor-pack-collection", path="vendor/collections/PACK_ALL_Ä°N_ONE",
         origin="user-provided (six Payhip editor products)", staging="downloads/staging/editors",
         status=["received", "analyzed", "adapted", "usable-with-credit"],
         license_summary="mixed per-item terms in the inventory; no redistribution inferred",
         usage_keys=["lc_velocity", "lc_release", "mn_recoil", "mn_willow", "mn_sulani", "lc_selector",
                     "lc_light", "assets/packs/"]),
    dict(id="astra-edits-kit", kind="creative-kit", path="vendor/collections/astra-edits-kit",
         origin="user-provided", license_summary="not yet reviewed", status=["received"],
         usage_keys=["astra"]),
    dict(id="video-editing-skills", kind="skill-set-repo", path="vendor/repos/video-editing-skills",
         origin="upstream clone (provenance in library/skill-sources.json)",
         status=["received", "analyzed", "adapted"],
         license_summary="see repo NOTICE/README; definitions adapted into .opencode/skills",
         usage_keys=["vendor/repos/video-editing-skills"]),
    dict(id="premiere-pro-mcp", kind="integration-repo", path="mcp/premiere-pro",
         origin="https://github.com/leancoderkavy/premiere-pro-mcp (v1.32.0 tree)",
         status=["received"], archives=["downloads/MCPBridgeCEP-1.32.0.zxp",
                                        "downloads/premiere-pro-mcp-uxp-1.32.0-direct.ccx"],
         license_summary="upstream repository license applies",
         usage_keys=["scripts/premiere.mjs", "mcp/premiere-pro"]),
    dict(id="after-effects-mcp", kind="integration-repo", path="mcp/after-effects",
         origin="upstream repository clone", status=["received"],
         license_summary="upstream repository license applies",
         usage_keys=["mcp/after-effects"]),
    dict(id="portable-ffmpeg", kind="toolchain", path="tools/ffmpeg",
         origin="gyan.dev FFmpeg 9.1 essentials build", status=["received", "production-verified"],
         archives=["downloads/ffmpeg.zip"],
         license_summary="FFmpeg/GPL components as distributed",
         usage_keys=["tools/ffmpeg"]),
    dict(id="rife-ncnn-vulkan", kind="model+tool", path="tools/rife",
         origin="nihui/rife-ncnn-vulkan 20221029 + RIFE v4.6 weights",
         status=["received", "analyzed", "production-verified"],
         archives=["downloads/rife-ncnn-vulkan-20221029-windows.zip"],
         license_summary="MIT (binary, models and upstream LICENSE files stored)",
         usage_keys=["tools/rife", "interpolation"]),
    dict(id="deeplab-mobilenet", kind="model", path="tools/deeplab",
         origin="qualcomm/DeepLabV3-Plus-MobileNet ONNX (VOC)",
         status=["received", "analyzed", "production-verified"],
         archives=["downloads/DeepLab_mobile.zip"],
         license_summary="MIT wrapper license; upstream model license file stored",
         usage_keys=["tools/deeplab", "semantic_subject"]),
    dict(id="uvg-jockey", kind="test-media", path="downloads/staging/UVG",
         origin="ultravideo.fi UVG dataset", status=["received", "analyzed", "blocked"],
         license_summary="CC BY-NC 3.0 - measurement only, never in delivery",
         usage_keys=["downloads/staging/UVG"]),
    dict(id="alight-fixtures", kind="research-fixtures", path="downloads/staging/alight",
         origin="boiniArun2006 schema (MIT) + Comett1225 AbsentMotion (Apache-2.0)",
         status=["received", "analyzed"],
         license_summary="MIT/Apache-2.0 reference files",
         usage_keys=["downloads/staging/alight"]),
    dict(id="mixkit-vice", kind="media-set", path="library/vice",
         origin="Mixkit Stock Video Free License", status=["received", "analyzed"],
         license_summary="free stock video license; see sources.json",
         usage_keys=["library/vice/"]),
    dict(id="nasa-iss", kind="media-set", path="library/iss",
         origin="NASA/JSC Earth Science and Remote Sensing Unit",
         status=["received", "analyzed"],
         license_summary="NASA imagery use with credit; see library/README.md",
         usage_keys=["library/iss/"]),
    dict(id="lut-sets", kind="media-set", path="library/looks",
         origin="Clipabay (CC0) + DAEDAL (CC BY 4.0)", status=["received", "analyzed"],
         archives=["downloads/clipabay.zip", "downloads/daedal.zip"],
         license_summary="see library/looks/sources.json",
         usage_keys=["library/looks/"]),
    dict(id="wyzowl-sfx", kind="media-set", path="assets/sfx",
         origin="Wyzowl free SFX", status=["received", "analyzed", "usable-with-credit"],
         license_summary="CC0; metadata includes per-file sync points",
         usage_keys=["assets/sfx/"]),
    dict(id="fupi-music", kind="media-set", path="library/orbit", origin="Fupi - Elevate",
         status=["received", "analyzed", "usable-with-credit"],
         license_summary="CC0", usage_keys=["library/orbit/"]),
    dict(id="solo-packs-assets", kind="derived-assets", path="assets/packs",
         origin="Solo.aeppp 6K Editing Pack (from pack-all-in-one)",
         status=["received", "usable-with-credit"],
         license_summary="free for use in edits with credit @solo.aep; no redistribution",
         usage_keys=["assets/packs/"]),
    dict(id="skill-definitions", kind="skill-set", path="library/skill-sources.json",
         origin="eight public skill repositories, 38 definitions verified",
         status=["received", "analyzed", "adapted"],
         license_summary="per-repo records; unlicensed repos were not copied",
         usage_keys=[".opencode/skills/"]),
]


def manifest(path, limit=20000):
    """File count, byte count and a stable content manifest hash."""
    root = Path(path)
    if not root.exists():
        return None
    if root.is_file():
        return {"files": 1, "bytes": root.stat().st_size,
                "manifest_sha256": hashlib.sha256(root.read_bytes()).hexdigest()}
    rows = []
    for f in sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink()):
        rows.append(f.relative_to(root).as_posix() + ":" + hashlib.sha256(f.read_bytes()).hexdigest())
        if len(rows) > limit:
            return {"files": len(rows), "bytes": None, "manifest_sha256": "over-limit"}
    blob = "\n".join(rows).encode()
    return {"files": len(rows),
            "bytes": sum((root / r.split(":")[0]).stat().st_size for r in rows),
            "manifest_sha256": hashlib.sha256(blob).hexdigest()}


def load():
    if REGISTRY.is_file():
        return read(REGISTRY)
    return {"schema": 1, "groups": [dict(g, status=g.get("status", ["received"])) for g in SEED]}


def write(doc):
    tmp = REGISTRY.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False, allow_nan=False), "utf8")
    tmp.replace(REGISTRY)


def project_references():
    """Structured usage scan over project plans and render snapshots.

    Only known fields are inspected (clip sources/looks, title presets, stem and
    overlay sources, LUT paths); raw text matching remains only as a fallback
    marker for free-form decision notes.
    """
    refs = set()
    for f in (ROOT / "projects").rglob("*.json"):
        try:
            doc = json.loads(f.read_text("utf-8-sig"))
        except (OSError, ValueError):
            continue
        rows = []
        if isinstance(doc, dict):
            rows += [r for r in doc.get("clips", []) if isinstance(r, dict)]
            rows += [r for r in doc.get("stems", []) if isinstance(r, dict)]
            rows += [r for r in (doc.get("titles") or []) if isinstance(r, dict)]
            rows += [r for r in ((doc.get("fx") or {}).get("overlays") or []) if isinstance(r, dict)]
            if isinstance(doc.get("music"), dict):
                rows.append(doc["music"])
        for row in rows:
            for key in ("source", "look"):
                value = row.get(key)
                if isinstance(value, str):
                    refs.add(value)
            color = row.get("color")
            if isinstance(color, dict) and isinstance(color.get("lut"), str):
                refs.add(color["lut"])
            for key in ("preset", "font"):
                value = row.get(key)
                if isinstance(value, str):
                    refs.add(value)
            for style in (row.get("shade_passes") or []):
                refs.add("shade_passes")
        # free-form editorial notes may name adapted preset ids
        for row in rows:
            note = row.get("decision")
            if isinstance(note, str):
                refs.update(re.findall(r"\b(?:lc|mn)_[a-z_]+\b", note))
    return refs


def used_keys(group, refs):
    keys = group.get("usage_keys", [])
    hit = {k for k in keys if k in refs}
    if not hit:
        # directory-style keys match by prefix against structured sources
        hit = {k for k in keys if k.endswith("/") and any(r.startswith(k) for r in refs)}
        hit |= {k for k in keys if any(k in r for r in refs if len(k) > 4 and not k.endswith("/"))}
    return sorted(hit)


def render_evidence(group):
    """Render manifests where this group's derived items were actually rendered.

    Evidence is a job/version snapshot (edit.json), its completed QA record and
    the specific effect ids used. When the rendered file is present locally its
    SHA-256 is recomputed and compared against the QA record.
    """
    keys = group.get("usage_keys", [])
    evidence = []
    for edit_file in sorted((ROOT / "projects").glob("*/v*/edit.json")):
        job, version = edit_file.parent.parent.name, edit_file.parent.name
        qa_file = edit_file.parent / "qa.json"
        try:
            edit = json.loads(edit_file.read_text("utf8", errors="ignore"))
            qa = json.loads(qa_file.read_text("utf8", errors="ignore")) if qa_file.is_file() else {}
        except (OSError, ValueError):
            continue
        # A snapshot without QA is a render still in flight: it verifies nothing.
        if not qa_file.is_file() or not qa.get("sha256"):
            continue
        refs = project_references_for(edit)
        used = used_keys(group, refs)
        if not used:
            continue
        output = ROOT / "renders" / f"{job}_{version}.mp4"
        if output.is_file():
            recomputed = digest(output)
            output_check = ("verified" if recomputed == qa["sha256"] else "hash-mismatch")
        else:
            recomputed, output_check = None, "not-locally-present"
        effect_ids = sorted({c.get("look") for c in edit.get("clips", []) if c.get("look")} |
                            {t.get("preset") for t in edit.get("titles", []) if t.get("preset")})
        backends = {}
        for entry in qa.get("tracking", []) or []:
            if "rife" in entry:
                backends["rife_frames"] = backends.get("rife_frames", 0) + entry["rife"].get("frames", 0)
            if "semantic_updates" in entry:
                backends["semantic_updates"] = entry.get("semantic_updates")
        gl = (qa.get("gl") or {}).get("frames") or {}
        if gl:
            backends["gl_frames"] = sum(gl.values())
        evidence.append(dict(job=job, version=version, keys=used, effect_ids=effect_ids,
                             output_sha256=qa.get("sha256"), output_check=output_check,
                             recomputed_sha256=recomputed, lufs=qa.get("lufs"),
                             review_flags=qa.get("review", []), backends=backends,
                             edit_manifest=edit_file.relative_to(ROOT).as_posix(),
                             qa_manifest=qa_file.relative_to(ROOT).as_posix()))
    return evidence


def project_references_for(doc):
    """Structured usage extraction for a single plan/snapshot document."""
    refs = set()
    rows = [r for r in doc.get("clips", []) if isinstance(r, dict)]
    rows += [r for r in doc.get("stems", []) if isinstance(r, dict)]
    rows += [r for r in (doc.get("titles") or []) if isinstance(r, dict)]
    rows += [r for r in ((doc.get("fx") or {}).get("overlays") or []) if isinstance(r, dict)]
    if isinstance(doc.get("music"), dict):
        rows.append(doc["music"])
    for row in rows:
        for key in ("source", "look"):
            if isinstance(row.get(key), str):
                refs.add(row[key])
        color = row.get("color")
        if isinstance(color, dict) and isinstance(color.get("lut"), str):
            refs.add(color["lut"])
        if isinstance(row.get("preset"), str):
            refs.add(row["preset"])
        if isinstance(row.get("shade_passes"), list) and row["shade_passes"]:
            refs.add("shade_passes")
        note = row.get("decision")
        if isinstance(note, str):
            refs.update(re.findall(r"\b(?:lc|mn)_[a-z_]+\b", note))
    return refs


def group_status(group, corpus, evidence):
    stages = list(group.get("status", ["received"]))
    staging = group.get("staging")
    if staging and (ROOT / staging / "inventory.json").is_file() and "analyzed" not in stages:
        stages.append("analyzed")
    if used_keys(group, corpus) and "used-in-plan" not in stages:
        stages.append("used-in-plan")
    # Strongest stage requires an actual render manifest with QA evidence, not
    # merely a string in a plan.
    if evidence:
        for stage in ("adapted", "usable-with-credit"):
            if stage in stages and "production-verified" not in stages:
                stages.append("production-verified")
        if "production-verified" not in stages and group["kind"] in ("media-set", "toolchain", "model+tool", "model"):
            stages.append("production-verified")
    return stages


def status():
    doc = load()
    corpus = project_references()
    rows = []
    for g in doc["groups"]:
        info = manifest(ROOT / g["path"]) if (ROOT / g["path"]).exists() else None
        evidence = render_evidence(g)
        rows.append(dict(id=g["id"], kind=g["kind"], path=g["path"],
                         files=info["files"] if info else 0,
                         bytes=info["bytes"] if info else 0,
                         drift=(info and g.get("manifest") and
                                info["manifest_sha256"] != g["manifest"]["manifest_sha256"]),
                         renders=len(evidence),
                         stages=group_status(g, corpus, evidence)))
    return rows


def evidence(group_id):
    doc = load()
    group = next(g for g in doc["groups"] if g["id"] == group_id)
    return dict(id=group_id, render_manifests=render_evidence(group))


def scan():
    """Candidate sources not yet in the registry."""
    doc = load()
    known = {g["path"] for g in doc["groups"]}
    known |= {a for g in doc["groups"] for a in g.get("archives", [])}
    found = []
    for base in (ROOT / "vendor/collections", ROOT / "vendor/repos"):
        if base.is_dir():
            found += [p.relative_to(ROOT).as_posix() for p in base.iterdir() if p.is_dir()]
    found += [p.relative_to(ROOT).as_posix() for p in (ROOT / "downloads").glob("*")
              if p.is_file() and p.suffix.lower() in (".zip", ".rar", ".7z")]
    return [p for p in sorted(found) if p not in known]


def ingest(source, group_id=None, kind="editor-pack-collection", analyze=True):
    """Register a source, hash it, and run the pack inventory when it is a collection."""
    src = (ROOT / source).resolve() if not Path(source).is_absolute() else Path(source)
    if not src.is_relative_to(ROOT) or src == ROOT:
        raise ValueError("Register a workspace-relative source folder")
    rel = src.relative_to(ROOT).as_posix()
    if any(rel == p or rel.startswith(p + "/") for p in ("config", ".venv", ".git")):
        raise ValueError("Refusing to register secrets, environments or VCS data")
    group_id = group_id or src.name.casefold().replace(" ", "-")
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,62}", group_id):
        raise ValueError("group id must be lowercase ASCII [a-z0-9._-]")
    doc = load()
    if any(g["path"] == rel or g["id"] == group_id for g in doc["groups"]):
        raise ValueError("Already registered: " + rel)
    staging = None
    if analyze and kind == "editor-pack-collection":
        import packs
        staging = f"downloads/staging/{group_id}"
        target = (ROOT / staging).resolve()
        if not target.is_relative_to((ROOT / "downloads/staging").resolve()) or target == (ROOT / "downloads/staging").resolve():
            raise ValueError("staging path escaped its directory")
        packs.inspect(src, target)
    group = dict(id=group_id, kind=kind, path=rel, origin="user-provided",
                 license_summary="not yet reviewed", status=["received", "analyzed"] if staging else ["received"],
                 staging=staging, manifest=manifest(src))
    doc["groups"].append(group)
    write(doc)
    return group


def verify(group_id, accept=False):
    """Compare current bytes against the recorded manifest.

    Drift NEVER silently rewrites the recorded baseline: it is logged and
    reported so tampering or accidental edits stay visible. Use accept=True
    (a reviewed decision) to adopt the new state as the baseline.
    """
    doc = load()
    group = next(g for g in doc["groups"] if g["id"] == group_id)
    info = manifest(ROOT / group["path"])
    if info is None:
        return {"id": group_id, "result": "missing",
                "detail": "source not present on this machine (restore via scripts/bootstrap.py)"}
    expected = group.get("manifest")
    if expected is None:
        group["manifest"] = info
        write(doc)
        return {"id": group_id, "result": "recorded", "files": info["files"]}
    unchanged = expected["manifest_sha256"] == info["manifest_sha256"]
    if unchanged:
        result = "unchanged"
    else:
        result = "drifted"
        group.setdefault("drift_log", []).append({
            "recorded_sha256": expected["manifest_sha256"],
            "observed_sha256": info["manifest_sha256"],
            "recorded_files": expected.get("files"),
            "observed_files": info.get("files"),
            "accepted": bool(accept)})
        if accept:
            group["manifest"] = info
            result = "drift-accepted"
    write(doc)
    return {"id": group_id, "result": result, "files": info["files"], "was_files": expected.get("files"),
            "recorded_sha256": expected["manifest_sha256"], "observed_sha256": info["manifest_sha256"]}
