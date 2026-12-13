"""Install the repository's client-side gates (Git hooks).

Server-side rulesets block force-push and deletion on `main`; required status
checks are not available on this plan, so the missing enforcement is bound at
runtime: `pre-push` runs the content audit and the fast contract suite, and
refuses to push failing work to `main`. This complements - never replaces - CI.

  python scripts/install_hooks.py
"""
import os
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / ".git/hooks/pre-push"

HOOK_BODY = r'''#!/bin/sh
# AI Video Studio gate: block pushes that fail local audit/contract checks.
# Emergency escape (record why in CONTINUE.md): AVS_SKIP_HOOK=1 git push
if [ "$AVS_SKIP_HOOK" = "1" ]; then
  echo "pre-push skipped by AVS_SKIP_HOOK (document the reason in CONTINUE.md)"
  exit 0
fi
PY=".venv/Scripts/python.exe"
[ -x "$PY" ] || PY="python3"
echo "[gate] repository content audit"
"$PY" scripts/audit_repo.py --staged || exit 1
echo "[gate] fast contract suite (engine)"
"$PY" -m unittest discover -s engine -p "test_engine.py" -q || exit 1
if command -v gh >/dev/null 2>&1; then
  # Advisory only: a failed previous run must not deadlock the push that fixes it.
  STATE=$(gh run list --limit 1 --json conclusion --jq '.[0].conclusion' 2>/dev/null)
  if [ "$STATE" = "failure" ]; then
    echo "warning: latest CI run failed - investigate after this push"
  fi
fi
echo "[gate] ok"
'''


def install():
    if not (ROOT / ".git").is_dir():
        raise SystemExit("not a git repository")
    HOOK.parent.mkdir(parents=True, exist_ok=True)
    HOOK.write_text(HOOK_BODY)
    HOOK.chmod(HOOK.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    print("installed", HOOK.relative_to(ROOT))
    shell = next((s for s in ("sh", "bash", r"C:\Program Files\Git\bin\bash.exe") if
                  (Path(s).is_file() if ":" in s else __import__("shutil").which(s))), None)
    if shell is None:
        print("installed", HOOK.relative_to(ROOT), "(self-test skipped: no shell found)")
        return 0
    result = subprocess.run([shell, str(HOOK)], capture_output=True, text=True, env={**os.environ})
    print(result.stdout.strip())
    return 0 if result.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(install())
