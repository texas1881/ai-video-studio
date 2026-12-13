"""Pre-commit / pre-push content audit for the AI Video Studio repository.

Checks tracked-or-staged content for:
  * secret material (tokens, keys, credential files)
  * absolute personal paths that break portability
  * oversized or media payloads that belong outside the repository
  * executables and archives that must not be redistributed here

Exit code 0 = clean; 1 = findings printed. Run:  python scripts/audit_repo.py [--staged]
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_BYTES = 6 * 1024 * 1024
SECRET_PATTERNS = [
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"), "GitHub token"),
    (re.compile(r"sk-[A-Za-z0-9]{20,}"), "API key"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS key id"),
    (re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"), "private key"),
    (re.compile(r"(?i)(api[_-]?key|secret|password)\s*[:=]\s*['\"][^'\"]{8,}"), "literal credential"),
]
PORTABLE_PATH = re.compile(r"[A-Z]:\\Users\\|/home/[a-z]+/|/Users/[a-z]+/")
BAD_SUFFIX = {".exe", ".dll", ".zip", ".rar", ".7z", ".zxp", ".ccx", ".mp4", ".mkv", ".mov",
              ".aep", ".aepx", ".prproj", ".ffx"}
ALLOWED_MEDIA_SUFFIX = {".mp3", ".wav", ".png", ".jpg", ".ttf", ".otf"}


def tracked_files():
    if "--staged" in sys.argv:
        raw = subprocess.check_output(["git", "diff", "--cached", "--name-only"], cwd=ROOT, text=True)
    else:
        raw = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True)
    return [ROOT / line for line in raw.splitlines() if line]


def main():
    findings = []
    files = [f for f in tracked_files() if f.is_file()]
    for f in files:
        rel = f.relative_to(ROOT).as_posix()
        size = f.stat().st_size
        if size > MAX_BYTES and f.suffix.lower() not in ALLOWED_MEDIA_SUFFIX:
            findings.append(f"{rel}: oversized ({size/1024**2:.1f} MB)")
        suffix = f.suffix.lower()
        if suffix in BAD_SUFFIX or (suffix == "" and f.name.lower().endswith((".exe", ".dll"))):
            findings.append(f"{rel}: binary/media payload should stay out of git ({suffix or 'no suffix'})")
        if f.name == "premiere-uxp.dpapi" or suffix == ".dpapi":
            findings.append(f"{rel}: credential file")
            continue
        if size > 2 * 1024 * 1024:
            continue  # size rule already covered; skip text scan on big files
        try:
            text = f.read_text("utf8", errors="ignore")
        except OSError:
            continue
        for pattern, label in SECRET_PATTERNS:
            m = pattern.search(text)
            if m:
                findings.append(f"{rel}: {label} match at offset {m.start()}")
        if PORTABLE_PATH.search(text):
            findings.append(f"{rel}: absolute personal path")
    if findings:
        print(f"AUDIT FAILED ({len(findings)} findings)")
        for line in findings:
            print(" -", line)
        return 1
    print(f"AUDIT CLEAN ({len(files)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
