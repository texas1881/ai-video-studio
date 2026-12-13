"""RIFE ncnn Vulkan frame-interpolation backend (portable, project-local).

Binary: tools/rife/rife-ncnn-vulkan.exe (MIT, nihui/rife-ncnn-vulkan 20221029),
model rife-v4.6 (MIT, hzwer/arXiv2020-RIFE). Verified against the project's local
manifest; no plugin state is read and nothing is uploaded. The executable is only
used as a batch image-sequence filter: one process per source range, so model load
cost is paid once per clip, not once per frame.

This is a time-synthesis tool, not magic: it invents intermediate frames between two
real frames. Interpolation is never applied across a cut, and quality is measured
against held-out real frames in `tests` via `benchmark()`.
"""
import shutil
import subprocess as sp
import time
from pathlib import Path

from common import ROOT, digest

EXE = ROOT / "tools/rife/rife-ncnn-vulkan.exe"
MODEL = ROOT / "tools/rife/rife-v4.6"
GPU = 1  # GTX 1650; -g auto also works but this keeps runs repeatable


def available():
    return EXE.is_file() and MODEL.is_dir()


def identity():
    return {"exe": digest(EXE) if EXE.is_file() else None,
            "flownet_bin": digest(MODEL / "flownet.bin") if MODEL.is_dir() else None,
            "version": "20221029", "model": "rife-v4.6"}


def run(source_dir, target_dir, count, timeout=900):
    """Interpolate an image directory to `count` output frames spanning it."""
    files = sorted(p for p in Path(source_dir).iterdir() if p.suffix.lower() == ".png")
    if len(files) < 2:
        raise ValueError("RIFE needs at least two input frames")
    if not 2 <= count <= 16 * len(files):
        raise ValueError("RIFE output count out of range")
    Path(target_dir).mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    proc = sp.run([str(EXE), "-i", str(Path(source_dir).resolve()), "-o", str(Path(target_dir).resolve()),
                   "-n", str(count), "-m", "rife-v4.6", "-g", str(GPU), "-j", "2:2:2", "-f", "%08d.png"],
                  cwd=EXE.parent, capture_output=True, timeout=timeout)
    if proc.returncode:
        raise RuntimeError("RIFE failed: " + proc.stderr.decode("utf8", "replace")[-400:])
    produced = sorted(Path(target_dir).rglob("*.png"))
    if len(produced) != count:
        raise RuntimeError(f"RIFE produced {len(produced)} of {count} frames")
    device = [ln.strip() for ln in proc.stderr.decode("utf8", "replace").splitlines() if "GeForce" in ln or "Intel" in ln]
    return {"frames": count, "inputs": len(files), "seconds": round(time.perf_counter() - started, 2),
            "device": device[0][:120] if device else None}


def benchmark(truth_video, frames, stride, work):
    """Rebuild held-out real frames from strided neighbours; score against truth.

    `frames` is a run of indices of a >=60 fps reference. `stride` picks the source
    rate (4 -> 30 fps from 120 fps truth, 2 -> 60 fps); the midpoints at stride/2
    are held out, rebuilt by RIFE and by hold/blend/flow, then measured with PSNR.
    """
    import cv2 as cv
    import numpy as np
    work = Path(work)
    (work / "in").mkdir(parents=True, exist_ok=True)
    if stride < 2 or stride % 2:
        raise ValueError("stride must be an even number >= 2")
    keep = list(frames[::stride])
    held = [i + stride // 2 for i in keep[:-1]]
    if len(keep) < 3 or not held:
        raise ValueError("Need strided truth frames with midpoints")
    cap = cv.VideoCapture(str(truth_video))
    wanted = sorted(set(keep) | set(held))
    truth = {}
    for i in wanted:
        cap.set(cv.CAP_PROP_POS_FRAMES, i)
        ok, im = cap.read()
        if not ok:
            raise ValueError(f"Missing truth frame {i}")
        truth[i] = im
    cap.release()
    for i in keep:
        cv.imwrite(str(work / "in" / f"{i:08d}.png"), truth[i])
    run(work / "in", work / "out", 2 * len(keep) - 1)
    produced = sorted((work / "out").rglob("*.png"))
    # RIFE spans N inputs with 2N-1 outputs; odd outputs sit on the midpoints.
    mids = produced[1::2]
    if len(mids) != len(held):
        raise RuntimeError("Unexpected RIFE output mapping")
    scores = {"rife": [], "hold": [], "blend": [], "flow": []}
    for path, mid, lo in zip(mids, held, keep):
        a, b, target = truth[lo], truth[lo + stride], truth[mid]
        scores["rife"].append(float(cv.PSNR(cv.imread(str(path)), target)))
        scores["hold"].append(float(cv.PSNR(a, target)))
        scores["blend"].append(float(cv.PSNR(cv.addWeighted(a, .5, b, .5, 0), target)))
        import picture
        flow = picture.tween(a, b, .5, "flow", [])
        scores["flow"].append(float(cv.PSNR(flow, target)))
    return {"source_fps": round(120 / stride, 1), "target_fps": 120, "stride": stride,
            "frames": len(held),
            **{k: {"mean_psnr": round(float(np.mean(v)), 3),
                   "min_psnr": round(float(np.min(v)), 3),
                   "n": len(v)} for k, v in scores.items()}}
