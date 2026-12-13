"""Environment doctor and capability benchmark for the local studio.

  python engine/studio.py doctor      # what this machine can actually do now
  python engine/studio.py benchmark  # measured encode / GL / semantic / interpolation costs

Reports are evidence, not promises: unavailable backends are named as such.
"""
import json
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

from common import FF, PROBE, ROOT, probe


def doctor():
    rows = {}

    def add(name, ok, detail):
        rows[name] = {"available": bool(ok), "detail": detail}

    add("python", True, sys.version.split()[0])
    add("platform", True, f"{platform.system()} {platform.release()} {platform.machine()}")
    add("ffmpeg", FF.is_file() or bool(shutil.which("ffmpeg")), str(FF if FF.is_file() else shutil.which("ffmpeg")))
    add("ffprobe", PROBE.is_file() or bool(shutil.which("ffprobe")), str(PROBE))
    add("node", bool(shutil.which("node")), subprocess.run(["node", "-v"], capture_output=True, text=True).stdout.strip() if shutil.which("node") else None)
    try:
        import cv2
        add("opencv", True, cv2.__version__ + f" cuda_devices={cv2.cuda.getCudaEnabledDeviceCount()}")
    except Exception as exc:
        add("opencv", False, type(exc).__name__)
    try:
        import onnxruntime
        add("onnxruntime", True, onnxruntime.__version__ + " " + ",".join(onnxruntime.get_available_providers()))
    except Exception:
        add("onnxruntime", False, "not installed")
    try:
        import semantic
        add("semantic-model", semantic.available(), semantic.MODEL.name if semantic.available() else "missing weights")
    except Exception as exc:
        add("semantic-model", False, type(exc).__name__)
    try:
        import rife
        add("rife", rife.available(), json.dumps(rife.identity()))
    except Exception:
        add("rife", False, "not installed")
    try:
        import moderngl
        ctx = moderngl.create_standalone_context(require=330)
        add("gl330", True, ctx.info.get("GL_RENDERER"))
    except Exception as exc:
        add("gl330", False, f"{type(exc).__name__}: no usable GL context")
    try:
        import prism
        add("opencl-prism", True, prism.backend().name)
    except Exception as exc:
        add("opencl-prism", False, type(exc).__name__)
    try:
        caps = subprocess.run([sys.executable, "-c", "import onnx,librosa,scenedetect; print('ok')"],
                              capture_output=True, text=True)
        add("analysis-stack", caps.returncode == 0, caps.stdout.strip() or caps.stderr[-80:])
    except Exception as exc:
        add("analysis-stack", False, type(exc).__name__)
    return rows


def benchmark():
    import numpy as np
    import cv2 as cv
    import tempfile
    results = {}
    frame = np.random.default_rng(1).integers(0, 255, (1920, 1080, 3), np.uint8)
    frame = cv.resize(frame, (1080, 1920))

    import color
    spec = dict(gamma=1.1, saturation=1.1, vibrance=.2, highlight_recovery=.5)
    t0 = time.perf_counter()
    for _ in range(8):
        color.apply_uint8(frame, spec)
    results["cpu_grade_ms_per_frame"] = round((time.perf_counter() - t0) / 8 * 1000, 2)
    try:
        import lens
        lens.reset()
        lens.apply(frame, grade=spec)  # warm-up
        t0 = time.perf_counter()
        for _ in range(8):
            lens.apply(frame, grade=spec)
        results["gl_grade_ms_per_frame"] = round((time.perf_counter() - t0) / 8 * 1000, 2)
        results["gl_renderer"] = lens.metrics.get("renderer")
    except Exception as exc:
        results["gl_grade_ms_per_frame"] = None
        results["gl_error"] = type(exc).__name__
    try:
        import semantic
        if semantic.available():
            t0 = time.perf_counter()
            semantic.raw_mask(frame, semantic.class_ids(["car"]))
            results["semantic_ms_per_frame"] = round((time.perf_counter() - t0) * 1000, 1)
        else:
            results["semantic_ms_per_frame"] = None
    except Exception as exc:
        results["semantic_ms_per_frame"] = None
        results["semantic_error"] = type(exc).__name__
    with tempfile.TemporaryDirectory(dir=ROOT / "cache") as work:
        work = Path(work)
        try:
            import rife
            if rife.available():
                (work / "in").mkdir()
                small = cv.resize(frame, (480, 270))
                cv.imwrite(str(work / "in" / "00000000.png"), small)
                cv.imwrite(str(work / "in" / "00000001.png"), np.full_like(small, 120))
                t0 = time.perf_counter()
                rife.run(work / "in", work / "out", 3, timeout=300)
                results["rife_480x270_s_per_pair_batch"] = round(time.perf_counter() - t0, 2)
            else:
                results["rife_480x270_s_per_pair_batch"] = None
        except Exception as exc:
            results["rife_480x270_s_per_pair_batch"] = None
            results["rife_error"] = type(exc).__name__
    # encoder probe: what delivery codecs exist on this machine
    run = subprocess.run([str(FF), "-hide_banner", "-encoders"], capture_output=True, text=True)
    codecs = {name: name in run.stdout for name in
              ("libx264", "h264_nvenc", "hevc_nvenc", "h264_qsv", "libx265", "libsvtav1", "prores_ks")}
    results["encoders"] = codecs
    return results
