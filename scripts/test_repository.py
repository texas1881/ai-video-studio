import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import audit_repo
from package_source import package


class Repository(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(audit_repo, "ROOT", self.root))
        audit_repo.git("init", "-q")
        (self.root / "engine").mkdir()
        self.file = self.root / "engine/studio.py"
        self.file.write_text("print(1)")
        self.commit()

    def commit(self):
        audit_repo.git("add", ".")
        audit_repo.git("-c", "user.name=fixture", "-c", "user.email=test@example.invalid",
                       "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")

    def test_index_not_worktree(self):
        self.file.write_text("gh" + "p_" + "a" * 32)
        audit_repo.git("add", ".")
        self.file.write_text("print(2)")
        self.assertIn("token", list(audit_repo.inspect(*next(audit_repo.entries()))))

    def test_removed_payload_in_intermediate_commit(self):
        path = self.root / "recording.mp3"
        path.write_bytes(b"sample")
        self.commit()
        path.unlink()
        self.commit()
        with patch("sys.argv", ["audit", "--range", "HEAD~2", "HEAD"]):
            self.assertEqual(audit_repo.main(), 1)

    def test_archive(self):
        with self.assertRaises(ValueError):
            package("../bad", self.root/"bad")
        self.file.write_text("unstaged")
        outputs = []
        for folder in ("a", "b"):
            package("v1.2.3", self.root/folder)
            path = next((self.root/folder).glob("*.zip"))
            with zipfile.ZipFile(path) as archive:
                self.assertEqual(archive.read("engine/studio.py"), b"print(1)")
            outputs.append(path.read_bytes())
        self.assertEqual(*outputs)
