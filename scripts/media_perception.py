"""Local video evidence, no uploads. Requires the workspace FFmpeg build."""
import argparse
import json
import math
import re
import subprocess
from pathlib import Path

BIN = Path(__file__).resolve().parents[1] / "tools/ffmpeg/ffmpeg-9.1-essentials_build/bin"
args = argparse.ArgumentParser()
args.add_argument("source", type=Path)
args.add_argument("output", type=Path)
args.add_argument("--interval", type=float, default=1)
args.add_argument("--threshold", type=float, default=.32)
opts = args.parse_args()
if not (math.isfinite(opts.interval) and opts.interval > 0 and 0 < opts.threshold <= 1):
    args.error("Use a positive interval and threshold in (0,1].")
src = opts.source.resolve(strict=True)
out = opts.output.resolve()
if not src.is_file():
    args.error("Local file required")

def run(tool, *params):
    return subprocess.run([str(BIN / (tool + ".exe")), *map(str, params)],
                          check=True, capture_output=True, encoding="utf8", errors="replace")

info = json.loads(run("ffprobe", "-v", "error", "-protocol_whitelist", "file", "-show_entries",
    "stream=index,codec_type,codec_name,width,height,avg_frame_rate,sample_rate,channels,start_time,duration,color_space,color_transfer:format=duration,size",
    "-of", "json", src).stdout)
if not any(s["codec_type"] == "video" for s in info["streams"]):
    args.error("Video stream required")
out.mkdir(parents=True, exist_ok=False)
base = ["-hide_banner", "-nostdin", "-xerror", "-n", "-protocol_whitelist", "file", "-i", src]
duration = float(info["format"]["duration"])
step = max(opts.interval, duration / 120)
# Select actual decoded frames, retaining PTS even with variable frame rates.
filters = (f"setpts=PTS-STARTPTS,select='isnan(prev_selected_t)+gte(t-prev_selected_t,{step})"
           f"+gt(scene,{opts.threshold})',scale=768:-2,showinfo")
log = run("ffmpeg", *base, "-map", "0:v:0", "-vf", filters, "-fps_mode", "vfr",
          "-frames:v", "240", "-q:v", "2", out / "sample_%03d.jpg").stderr
pts = [float(t) for t in re.findall(r"showinfo[^\n]*?\bpts_time:\s*([0-9.eE+-]+)", log)]
images = sorted(out.glob("sample_*.jpg"))
if not images or len(images) != len(pts):
    raise RuntimeError("Sample timestamps and files disagree")
samples = [{"seconds": t, "file": f.name} for t, f in zip(pts, images)]
scene = run("ffmpeg", "-v", "error", *base, "-map", "0:v:0", "-vf",
    f"setpts=PTS-STARTPTS,select='gt(scene,{opts.threshold})',metadata=mode=print:key=lavfi.scene_score:file=-",
    "-an", "-f", "null", "-").stdout
cuts = [{"seconds": float(t), "score": float(score)} for t, score in
        re.findall(r"pts_time:\s*(\S+)\s+lavfi.scene_score=(\S+)", scene)]
audio = None
if any(s["codec_type"] == "audio" for s in info["streams"]):
    log = run("ffmpeg", "-v", "error", *base, "-map", "0:a:0", "-vn", "-af",
        "aresample=48000,asetpts=PTS-STARTPTS,asetnsamples=n=480:p=0,astats=metadata=1:reset=1,"
        "ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-", "-f", "null", "-").stdout
    levels = [(float(t), max(-120., float(v))) for t, v in
              re.findall(r"pts_time:\s*(\S+)\s+lavfi.astats.Overall.RMS_level=(\S+)", log)]
    if not levels:
        raise RuntimeError("No decoded audio levels")
    attacks, previous = [], -120.
    for t, level in levels:
        if level > -45 and level - previous >= 9 and (not attacks or t-attacks[-1] > .1):
            attacks.append(t)
        previous = level
    audio = {"window_ms": 10, "max_window_rms_dbfs": max(v for _, v in levels),
             "attack_candidates_seconds": attacks, "windows": len(levels)}
    (out / "rms.csv").write_text("seconds,rms_dbfs\n" + "".join(f"{t},{v}\n" for t,v in levels))
report = {"probe": info, "time_origin": "first PTS of each stream; consult start_time for offsets",
          "frames": samples, "sample_limit_reached": len(samples) == 240,
          "scene_threshold": opts.threshold, "cut_candidates": cuts, "audio": audio}
(out / "evidence.json").write_text(json.dumps(report, indent=2), encoding="utf8")
print(json.dumps({"samples":len(samples), "cuts":len(cuts), "audio_windows":audio and audio["windows"]}))
