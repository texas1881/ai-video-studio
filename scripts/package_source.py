"""Reproducible source snapshot of committed engine and scripts only."""
import hashlib
import re
import sys
import zipfile
from pathlib import Path

from audit_repo import SOURCE, entries, git, inspect


def package(version, dest):
    if not re.fullmatch(r"v[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}", version):
        raise ValueError("expected vMAJOR.MINOR.PATCH")
    commit = git("rev-parse", "HEAD").decode().strip()
    files = {}
    for name, mode, oid in sorted(entries(commit)):
        if list(inspect(name, mode, oid)):
            raise ValueError(f"unsafe tree: {name!r}")
        if SOURCE.fullmatch(name):
            files[name] = git("cat-file", "blob", oid)
    if "engine/studio.py" not in files:
        raise ValueError("missing engine")
    files["REVISION"] = (commit + "\n").encode()
    dest.mkdir(parents=True, exist_ok=False)
    path = dest / f"studio-{version}.zip"
    with zipfile.ZipFile(path, "x") as archive:
        for name, data in files.items():
            member = zipfile.ZipInfo(name)
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            archive.writestr(member, data)
    with zipfile.ZipFile(path) as archive:
        if archive.namelist() != list(files) or any(archive.read(n) != files[n] for n in files):
            raise ValueError("archive readback mismatch")
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    path.with_suffix(".zip.sha256").write_bytes(f"{sha}  {path.name}\n".encode())


if __name__ == "__main__":
    package(sys.argv[1], Path("dist"))
