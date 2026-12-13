"""Inspect Git objects, never unstaged replacements. Findings omit content."""
import argparse
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 6 * 1024 * 1024
SOURCE = re.compile(r"(?:engine|scripts)/[\w.-]+\.(?:py|json|lock|md|jsx|mjs|cl|cjs|html)")
OTHER = re.compile(r"(?:README\.md|AGENTS\.md|CONTINUE\.md|CODEOWNERS|\.gitignore|\.gitattributes|"
                   r"library/README\.md|\.github/workflows/[\w-]+\.yml|"
                   r"(?:docs|\.opencode)/[\w./-]+\.(?:md|json))")
CHECKS = {
    "token": r"(?:gh[pousr]_|github_pat_|sk-)[\w-]{20,}|AKIA[0-9A-Z]{16}",
    "private key": r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    "credential": r"""(?i)(?:api[_-]?key|secret|password|token)['"]?\s*[:=]\s*['"][^'"\r\n]{8,}['"]""",
    "personal path": r"(?i)(?:[a-z]:[\\/]+users[\\/]+|/(?:home|users)/)[\w.-]+[\\/]",
}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def entries(tree=None):
    raw = git("ls-tree", "-rz", tree) if tree else git("ls-files", "-sz")
    for row in raw.split(b"\0"):
        if not row:
            continue
        header, name = row.split(b"\t", 1)
        mode, middle, last = header.decode().split()
        if not tree and last != "0":
            raise ValueError("unmerged index")
        yield name.decode(), mode, last if tree else middle


def inspect(name, mode, oid):
    if mode not in ("100644", "100755"):
        yield "unsupported file mode"
        return
    if not (SOURCE.fullmatch(name) or OTHER.fullmatch(name)) or Path(name).name.startswith(".env"):
        yield "outside source policy"
    if int(git("cat-file", "-s", oid)) > MAX_BYTES:
        yield "oversized"
        return
    try:
        text = git("cat-file", "blob", oid).decode()
    except UnicodeError:
        yield "binary"
        return
    if "\0" in text or text.startswith("version https://git-lfs.github.com/spec/"):
        yield "binary or LFS"
    for reason, pattern in CHECKS.items():
        if re.search(pattern, text):
            yield reason


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--staged", action="store_true", help="audit the complete index")
    mode.add_argument("--range", nargs=2, metavar=("BASE", "TIP"))
    mode.add_argument("--history", action="store_true")
    args = parser.parse_args()
    trees = [None]
    if args.history:
        trees = git("rev-list", "--all").decode().splitlines()
    elif args.range:
        base, tip = args.range
        trees = [tip, *git("rev-list", tip, "^" + base).decode().splitlines()]
    seen = set()
    errors = 0
    for tree in trees:
        for item in entries(tree):
            if item in seen:
                continue
            seen.add(item)
            for reason in inspect(*item):
                print(ascii(item[0]), reason)
                errors += 1
    print(f"{len(seen)} distinct path/blob pairs; {errors} findings")
    return int(bool(errors) or not seen)


if __name__ == "__main__":
    raise SystemExit(main())
