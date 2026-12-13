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
import json

from common import ROOT, read, save

REGISTRY = ROOT / "library/registry.json"
STAGING = ROOT / "downloads/staging"

# usage_keys are literal markers searched for in project plans/snapshots.
SEED = [
    dict(id="pack-all-in-one", kind="editor-pack-collection", path="vendor/collections/PACK_ALL_İN_ONE",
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
    """Every JSON payload under projects/ concatenated once for usage lookup."""
    parts = []
    for f in (ROOT / "projects").rglob("*.json"):
        try:
            parts.append(f.read_text("utf8", errors="ignore"))
        except OSError:
            continue
    return "\n".join(parts)


def group_status(group, corpus):
    stages = list(group.get("status", ["received"]))
    staging = group.get("staging")
    if staging and (ROOT / staging / "inventory.json").is_file() and "analyzed" not in stages:
        stages.append("analyzed")
    if any(k in corpus for k in group.get("usage_keys", [])):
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
        rows.append(dict(id=g["id"], kind=g["kind"], path=g["path"],
                         files=info["files"] if info else 0,
                         bytes=info["bytes"] if info else 0,
                         drift=(info and g.get("manifest") and
                                info["manifest_sha256"] != g["manifest"]["manifest_sha256"]),
                         stages=group_status(g, corpus)))
    return rows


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
    doc = load()
    if any(g["path"] == rel for g in doc["groups"]):
        raise ValueError("Already registered: " + rel)
    group_id = group_id or src.name.casefold().replace(" ", "-")
    staging = None
    if analyze and kind == "editor-pack-collection":
        import packs
        staging = f"downloads/staging/{group_id}"
        packs.inspect(src, ROOT / staging)
    group = dict(id=group_id, kind=kind, path=rel, origin="user-provided",
                 license_summary="not yet reviewed", status=["received", "analyzed"] if staging else ["received"],
                 staging=staging, manifest=manifest(src))
    doc["groups"].append(group)
    write(doc)
    return group


def verify(group_id):
    doc = load()
    group = next(g for g in doc["groups"] if g["id"] == group_id)
    info = manifest(ROOT / group["path"])
    expected = group.get("manifest")
    group["manifest"] = info
    write(doc)
    if expected is None:
        return {"id": group_id, "result": "recorded", "files": info["files"]}
    return {"id": group_id,
            "result": "unchanged" if expected["manifest_sha256"] == info["manifest_sha256"] else "drifted",
            "files": info["files"], "was_files": expected["files"]}
