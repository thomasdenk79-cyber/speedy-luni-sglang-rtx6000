import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("family_gate", ROOT / "scripts" / "family_gate.py")
family_gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(family_gate)


class FamilyGateTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.repo = Path(self.tempdir.name)
        self.git("init")
        self.git("config", "user.name", "Test User")
        self.git("config", "user.email", "test@example.invalid")
        (self.repo / "base.txt").write_text("base\n", encoding="utf-8")
        self.git("add", "base.txt")
        self.git("commit", "-m", "base")
        self.base = self.head()

    def tearDown(self):
        self.tempdir.cleanup()

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.repo), *args],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        ).stdout.strip()

    def head(self):
        return self.git("rev-parse", "HEAD")

    def commit(self, subject, body=""):
        (self.repo / "change.txt").write_text(subject + "\n", encoding="utf-8")
        self.git("add", "change.txt")
        args = ["commit", "-m", subject]
        if body:
            args.extend(["-m", body])
        self.git(*args)
        return self.head()

    @staticmethod
    def accepted():
        return [{"id": "QFN-TEST", "status": "ACCEPT"}]

    def test_nonexistent_revision_fails(self):
        errors = family_gate.land(self.accepted(), self.repo, self.base, "does-not-exist")
        self.assertTrue(any("does not exist" in error for error in errors), errors)
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "family_gate.py"),
             "land", "--engine", str(self.repo), self.base, "does-not-exist"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_missing_family_trailer_fails(self):
        new = self.commit("functional change")
        errors = family_gate.land(self.accepted(), self.repo, self.base, new)
        self.assertTrue(any("missing 'Family: QFN-...' trailer" in error for error in errors), errors)

    def test_diagnostic_subject_fails(self):
        new = self.commit("debug route counters", "Family: QFN-TEST")
        errors = family_gate.land(self.accepted(), self.repo, self.base, new)
        self.assertTrue(any("diagnostic commit" in error for error in errors), errors)

    def test_accept_family_with_trailer_passes(self):
        new = self.commit("NVFP4 KV fix", "Family: QFN-TEST")
        self.assertEqual(family_gate.land(self.accepted(), self.repo, self.base, new), [])


if __name__ == "__main__":
    unittest.main()
