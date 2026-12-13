"""Install only over a recognized Studio hook; Git supplies the POSIX shell."""
import stat
import subprocess
from pathlib import Path

BODY = """#!/bin/sh
# AI Video Studio gate:
set -eu
py=.venv/Scripts/python.exe
[ -x "$py" ] || py=.venv/bin/python
[ -x "$py" ] || py=python3
while read -r local_ref tip remote_ref old; do
  if [ "$remote_ref" = refs/heads/main ]; then
    echo "main requires a PR" >&2
    exit 1
  fi
  case "$tip" in 0000000000000000000000000000000000000000) continue ;; esac
  case "$old" in 0000000000000000000000000000000000000000) old=refs/remotes/origin/main ;; esac
  "$py" scripts/audit_repo.py --range "$old" "$tip" </dev/null
done
"""

if __name__ == "__main__":
    hook = Path(subprocess.check_output(["git", "rev-parse", "--git-path", "hooks/pre-push"],
                                        text=True).strip())
    if hook.exists() and "# AI Video Studio gate:" not in hook.read_text():
        raise SystemExit("Existing third-party hook; merge manually")
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text(BODY, encoding="utf8", newline="\n")
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR)
