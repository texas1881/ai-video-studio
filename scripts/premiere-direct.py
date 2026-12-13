"""CEP direct-export guard and postflight. No token access, no registry writes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid
import zipfile

ROOT = Path(__file__).resolve().parents[1]
HOST = Path(os.environ["ProgramFiles"]) / "Adobe/Adobe Premiere Pro 2026"
EXE = HOST / "Adobe Premiere Pro.exe"
PRESET = HOST / "MediaIO/systempresets/4E49434B_48323634/00 - Match Source - High bitrate.epr"
PANEL = Path(os.environ["APPDATA"]) / "Adobe/CEP/extensions/MCPBridgeCEP"
ZXP = ROOT / "downloads/MCPBridgeCEP-1.32.0.zxp"
MEDIA = ROOT / "tools/ffmpeg/ffmpeg-9.1-essentials_build/bin"
PS = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for buf in iter(lambda: f.read(1024 * 1024), b""):
            h.update(buf)
    return h.hexdigest()


def panel_check():
    if not ZXP.is_file() or sha(ZXP) != "7187cc0fcdf27fc4c7edc75215911aa5c8aff4405cf08bb1c19633fc43e776fe":
        return "release_hash_failed"
    if not (PANEL / "CSXS/manifest.xml").is_file():
        return "missing"
    with zipfile.ZipFile(ZXP) as archive:
        expected = {i.filename for i in archive.infolist() if not i.is_dir()}
        present = {p.relative_to(PANEL).as_posix() for p in PANEL.rglob("*") if p.is_file()}
        if present != expected:
            return "file_list_mismatch"
        for name in expected:
            path = PANEL / name
            if not path.resolve().is_relative_to(PANEL.resolve()) or path.read_bytes() != archive.read(name):
                return "content_mismatch"
    return "release_bytes_match"


def preflight():
    # Deliberately independent of the OpenCode UXP launcher and its DPAPI key.
    state = json.loads(subprocess.check_output([
        PS, "-NoProfile", "-NonInteractive", "-Command",
        "$p=Join-Path $env:ProgramFiles 'Adobe\\Adobe Premiere Pro 2026\\Adobe Premiere Pro.exe';"
        "$s=Get-AuthenticodeSignature -LiteralPath $p -ErrorAction Stop;"
        "$a=@(Get-Process 'Adobe Premiere Pro' -ErrorAction SilentlyContinue);"
        "[pscustomobject]@{signature=[string]$s.Status;adobe=($s.SignerCertificate.Subject -match 'CN=Adobe Inc\\.');"
        "version=(Get-Item $p).VersionInfo.ProductVersion;running=$a.Count;"
        "samePath=($a.Count -eq 1 -and $a[0].Path -eq $p)}|ConvertTo-Json -Compress"
    ]))
    cfg = json.loads((ROOT / "opencode.json").read_text(encoding="utf-8-sig"))
    env = cfg["mcp"]["servers"]["PremiereProMCP"]["environment"]
    ipc = Path(env["PREMIERE_TEMP_DIR"])
    state.update(panel=panel_check(), ipc=str(ipc), heartbeat_file=(ipc / "bridge-heartbeat.json").is_file(),
                 preset=PRESET.is_file() and sha(PRESET) == "8e146441a78703d87cae8ef02f874fd7e1313a07d51257da6703961dca13893c",
                 media_tools=all((MEDIA / f"{n}.exe").is_file() for n in ["ffmpeg","ffprobe"]),
                 authority=env["PREMIERE_MCP_CAPABILITIES"] == "inspect,edit,export,filesystem")
    state["local_ready"] = (state["signature"] == "Valid" and state["adobe"]
                            and state["panel"] == "release_bytes_match" and ipc.is_dir()
                            and state["preset"] and state["media_tools"] and state["authority"])
    return state


def postflight(file):
    file = file.resolve(strict=True)
    if file.parent != (ROOT / "renders").resolve() or file.suffix.lower() != ".mp4":
        sys.exit("Expected renders/*.mp4")
    before = sha(file)
    info = json.loads(subprocess.check_output([MEDIA / "ffprobe.exe", "-v", "error", "-protocol_whitelist", "file",
        "-count_frames", "-show_entries", "stream=codec_type,codec_name,width,height,avg_frame_rate,duration,nb_read_frames,sample_rate,channels",
        "-of", "json", file]))
    for kind, codec in (("video", "h264"), ("audio", "aac")):
        streams = [s for s in info["streams"] if s["codec_type"] == kind]
        if len(streams) != 1 or streams[0]["codec_name"] != codec or int(streams[0]["nb_read_frames"]) < 1:
            sys.exit(f"Missing, ambiguous or unexpected {kind} stream")
    subprocess.run([MEDIA / "ffmpeg.exe", "-v", "error", "-nostdin", "-xerror", "-protocol_whitelist", "file",
                    "-i", file, "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"], check=True)
    if before != sha(file):
        sys.exit("File changed during verification")
    print(json.dumps(dict(info, sha256=before, decoded=True, provenance="not established by decode"), indent=2))


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("check")
    sub.add_parser("launch")
    sub.add_parser("prepare").add_argument("project", type=Path)
    sub.add_parser("verify").add_argument("file", type=Path)
    args = parser.parse_args()
    if args.mode == "verify":
        return postflight(args.file)
    state = preflight()
    if args.mode == "check" or not state["local_ready"]:
        print(json.dumps(state, indent=2))
        return 0 if state["local_ready"] else 2
    if args.mode == "launch":
        if state["running"]:
            sys.exit("Premiere already running; no process changed.")
        env = {k:v for k,v in os.environ.items() if not k.upper().startswith(("PREMIERE_", "MCP_"))}
        env["PREMIERE_TEMP_DIR"] = state["ipc"]
        subprocess.Popen([EXE], cwd=HOST, env=env, close_fds=True)
        return
    if not state["samePath"] or not state["heartbeat_file"]:
        sys.exit("Missing matching process or heartbeat. Check get_bridge_telemetry.")
    project = args.project.resolve(strict=True)
    if not project.is_file() or not project.is_relative_to((ROOT / "projects").resolve()) or project.suffix.lower() != ".prproj":
        sys.exit("Expected a saved workspace Premiere project")
    job = uuid.uuid4().hex
    dest = ROOT / "renders" / f"{project.stem}_{job}.mp4"
    if not dest.parent.is_dir() or dest.exists():
        sys.exit("Output path unavailable")
    print(json.dumps(dict(output_path=str(dest), preset_path=str(PRESET), range="entire",
                          expected_project_path=str(project), overwrite=False, timeout_minutes=15,
                          audio_check="expect_signal", idempotency_key=job), indent=2))


if __name__ == "__main__":
    sys.exit(main())
