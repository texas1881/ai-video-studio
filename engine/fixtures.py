"""Shared test fixtures that keep the suite runnable on clean machines and CI.

The lab plans (engine/lab.json) reference `assets/Premiere_QA_120bpm.mp4`; that
historical clip is not tracked in git. When it is absent we synthesise a small
deterministic stand-in at the same path (gitignored) so timing, decode and
typography contracts still run everywhere. Never used in production outputs.
"""
from pathlib import Path
import subprocess

from common import BASE, ROOT

LAB = ROOT / "assets/Premiere_QA_120bpm.mp4"


def lab_clip():
    if LAB.is_file() and LAB.stat().st_size > 10_000:
        return LAB
    LAB.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([*BASE, "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=30",
                    "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=48000",
                    "-t", "8", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(LAB)], check=True)
    return LAB


def lab_plan(path):
    """Load a lab plan with fixture hashes refreshed (the synthetic stand-in
    differs byte-wise from the historical clip the plans were authored against).
    """
    import json
    from common import digest
    lab_clip()
    doc = json.loads(Path(path).read_text("utf-8-sig"))
    fingerprint = digest(LAB)
    rows = list(doc.get("clips", [])) + list(doc.get("stems", []))
    if doc.get("music"):
        rows.append(doc["music"])
    for item in rows:
        if isinstance(item, dict) and str(item.get("source", "")).endswith("Premiere_QA_120bpm.mp4"):
            item["sha256"] = fingerprint
    return doc
