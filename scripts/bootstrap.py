"""Re-acquisition and verification for everything intentionally kept out of git.

The repository tracks source, tests, manifests and license-clean assets. Tool
binaries, model weights, third-party originals and stock media live outside git;
this script restores and verifies them from the *recorded* provenance only
(registry / sources.json / skill-sources.json). Downloads are hash-checked and
nothing is executed.

  python scripts/bootstrap.py verify          # presence + SHA-256 report
  python scripts/bootstrap.py fetch-tools     # tools/ from downloads/ or recorded URLs
  python scripts/bootstrap.py fetch-media     # stock/media sets from their official pages
  python scripts/bootstrap.py fetch-repos     # vendor repos at recorded revisions
"""
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import urllib.request

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor"


def sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load(rel):
    p = ROOT / rel
    return json.loads(p.read_text("utf-8-sig")) if p.is_file() else None


def registry_groups():
    reg = load("library/registry.json")
    return reg["groups"] if reg else []


def verify(verbose=True):
    rows = []
    for group in registry_groups():
        path = ROOT / group["path"]
        exists = path.exists()
        manifest = group.get("manifest")
        current = None
        drift = None
        if exists and manifest:
            import importlib
            sys.path.insert(0, str(ROOT / "engine"))
            import registry as regmod
            current = regmod.manifest(path)
            drift = current and current["manifest_sha256"] != manifest["manifest_sha256"]
        rows.append(dict(id=group["id"], exists=exists, tracked_manifest=bool(manifest),
                         drift=bool(drift)))
        if verbose:
            state = "OK" if exists and not drift else ("DRIFT" if drift else "MISSING")
            print(f"{state:8s} {group['id']:24s} {group['path']}")
    missing = [r for r in rows if not r["exists"]]
    drifted = [r for r in rows if r["drift"]]
    print(f"\n{len(rows)} groups | missing {len(missing)} | drifted {len(drifted)}")
    return 0 if not missing and not drifted else 1


def fetch_tools():
    """Extract tool/model archives into tools/ using recorded provenance."""
    plans = {
        "ffmpeg": ("downloads/ffmpeg.zip", "tools/ffmpeg"),
        "rife-ncnn-vulkan": ("downloads/rife-ncnn-vulkan-20221029-windows.zip", "tools/rife"),
        "deeplab-mobilenet": ("downloads/DeepLab_mobile.zip", "tools/deeplab"),
    }
    for group in registry_groups():
        if group["id"] not in plans:
            continue
        archive_rel, target_rel = plans[group["id"]]
        archive, target = ROOT / archive_rel, ROOT / target_rel
        if target.exists():
            print("present  ", target_rel)
            continue
        if not archive.is_file():
            print("MISSING archive (re-download from the recorded origin):", archive_rel)
            continue
        target.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive) as z:
            for member in z.infolist():
                name = Path(member.filename).name
                if not name or member.is_dir():
                    continue
                if name.lower().endswith((".exe", ".dll", ".bin", ".param", ".onnx", ".data", ".txt", ".json")):
                    out = target / name
                    if not out.exists():
                        out.write_bytes(z.read(member))
        print("restored ", target_rel)
    return 0


def fetch_media():
    """Re-download stock media from the official URLs recorded in sources.json."""
    total = ok = 0
    for sources_rel in ("library/vice/sources.json", "library/looks/sources.json"):
        rows = load(sources_rel) or []
        for row in rows:
            path = ROOT / row["path"]
            total += 1
            if path.is_file() and sha256(path) == row["sha256"]:
                ok += 1
                continue
            url = row.get("download") or row.get("url")
            if not url or not str(url).startswith("https://"):
                print("manual   ", row["path"], "(no recorded download URL)")
                continue
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "ai-video-studio-bootstrap/1.0"})
                with urllib.request.urlopen(req, timeout=120) as resp:
                    data = resp.read()
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                got = sha256(path)
                state = "fetched " if got == row["sha256"] else "HASH MISMATCH"
                print(f"{state} {row['path']}")
                ok += got == row["sha256"]
            except Exception as exc:
                print("failed   ", row["path"], type(exc).__name__)
    print(f"media verified/fetched: {ok}/{total}")
    return 0 if ok == total else 1


def fetch_repos():
    rows = load("library/skill-sources.json") or []
    for row in rows:
        target = VENDOR / "repos" / row["repo"].rstrip("/").split("/")[-1]
        if target.is_dir():
            print("present  ", target.relative_to(ROOT).as_posix())
            continue
        print("clone    ", row["repo"], "->", target.relative_to(ROOT).as_posix(),
              "@", row.get("revision", "HEAD"))
        subprocess.run(["git", "clone", "--quiet", row["repo"], str(target)], check=False)
        if row.get("revision"):
            subprocess.run(["git", "checkout", "--quiet", row["revision"]], cwd=target, check=False)
    # Integration trees used at runtime by scripts/premiere.mjs.
    for group in registry_groups():
        if group["kind"] != "integration-repo":
            continue
        target = ROOT / group["path"]
        if target.is_dir():
            print("present  ", group["path"])
            continue
        origin = (group.get("origin") or "").split(" ")[0]
        if origin.startswith("https://"):
            print("clone    ", origin, "->", group["path"])
            target.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "clone", "--quiet", origin, str(target)], check=False)
    return 0


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "verify"
    sys.path.insert(0, str(ROOT / "engine"))
    result = {"verify": verify, "fetch-tools": fetch_tools,
              "fetch-media": fetch_media, "fetch-repos": fetch_repos}.get(command)
    if result is None:
        print(__doc__)
        raise SystemExit(2)
    raise SystemExit(result())
