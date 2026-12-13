from pathlib import Path
import hashlib
import json
import os
import subprocess as sp

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BIN = ROOT / "tools/ffmpeg/ffmpeg-9.1-essentials_build/bin"
FF = BIN / "ffmpeg.exe"
PROBE = BIN / "ffprobe.exe"
# Portable bundle is preferred (reproducible versions); fall back to a system
# FFmpeg on machines where the bundle is not installed (CI, Linux/macOS).
if not FF.is_file() or not PROBE.is_file():
    import shutil as _shutil
    FF = Path(_shutil.which("ffmpeg") or FF)
    PROBE = Path(_shutil.which("ffprobe") or PROBE)
DESIGN = json.loads((HERE / "design.json").read_text("utf8"))
os.environ.setdefault("NUMBA_CACHE_DIR", str(ROOT / "cache/numba"))
os.environ.setdefault("JOBLIB_TEMP_FOLDER", str(ROOT / "cache"))
BASE = [FF, "-nostdin", "-v", "error", "-xerror", "-n"]


def asset(name):
    if not isinstance(name,str) or Path(name).is_absolute() or Path(name).drive or ".." in Path(name).parts:
        raise ValueError("Use a project-relative source")
    p = (ROOT / name).resolve(strict=True)
    if p.is_relative_to(ROOT/"library"):
        relative=p.relative_to(ROOT).as_posix()
        group=relative.split("/")[1]
        if group in ("orbit","looks","iss","vice"):
            registry=p.with_suffix(".json") if group=="iss" else ROOT/"library"/group/"sources.json"
            for row in read(registry):
                if row["path"]==relative and row["sha256"]==digest(p):
                    if group=="orbit" and p.suffix!=".mp3":
                        break
                    return p
        raise ValueError("Unregistered or changed library source")
    if not p.is_file() or not p.is_relative_to(ROOT / "assets"):
        raise ValueError(f"Expected local assets/ file: {name}")
    return p


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(p):
    return json.loads(Path(p).read_text("utf-8-sig"))


def save(p, data):
    with Path(p).open("x", encoding="utf8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, allow_nan=False)


def probe(p, count=False):
    return json.loads(sp.check_output([PROBE, "-v", "error", "-protocol_whitelist", "file",
        *(["-count_frames"] if count else []), "-show_entries",
        "stream=codec_type,codec_name,width,height,avg_frame_rate,r_frame_rate,nb_read_frames,pix_fmt,start_time,duration,sample_rate,channels,color_transfer,color_space,color_primaries,color_range,bits_per_raw_sample:format=duration,size",
        "-of", "json", p]))


def audio(p, rate, channels=1, start=0, length=None):
    import numpy as np
    raw = sp.check_output([*BASE, "-protocol_whitelist", "file", "-ss", str(start), "-i", p,
        *(["-t", str(length)] if length is not None else []),
        "-map", "0:a:0", "-ar", str(rate), "-ac", str(channels), "-f", "f32le", "-"])
    return np.frombuffer(raw, dtype="<f4").reshape(-1, channels)
