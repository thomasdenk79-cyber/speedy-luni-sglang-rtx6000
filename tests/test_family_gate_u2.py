import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

import scripts.family_gate as family_gate


class FamilyGateU2Test(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "engine"
        self.repo.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Family Gate Test")
        self.git("config", "user.email", "family-gate@example.invalid")

        self.register = self.root / "families.yaml"
        shutil.copyfile(family_gate.REGISTER, self.register)
        data = yaml.safe_load(self.register.read_text(encoding="utf-8"))
        for family in data["families"]:
            if family["id"] == "QFN-U2-LOADER":
                family["status"] = "ACCEPT"
        self.register.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        self.register_patch = mock.patch.object(family_gate, "REGISTER", self.register)
        self.register_patch.start()
        self.addCleanup(self.register_patch.stop)
        self.families = family_gate.load()

    def git(self, *args):
        result = subprocess.run(
            ["git", "-C", self.repo, *args],
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip()

    def commit(self, subject, family="QFN-U2-LOADER"):
        marker = self.repo / "marker.txt"
        marker.write_text(subject + "\n", encoding="utf-8")
        self.git("add", "marker.txt")
        self.git("commit", "-m", subject, "-m", f"Family: {family}")
        return self.git("rev-parse", "HEAD")

    def test_unknown_family_is_rejected_from_actual_commit(self):
        old = self.commit("base")
        new = self.commit("loader feature", "QFN-U2-UNKNOWN")

        errors = family_gate.land(self.families, str(self.repo), old, new)

        self.assertTrue(any("is not ACCEPT" in error for error in errors), errors)

    def test_diagnostic_subject_is_rejected(self):
        old = self.commit("base")
        new = self.commit("debug: inspect loader route")

        errors = family_gate.land(self.families, str(self.repo), old, new)

        self.assertTrue(any("diagnostic commit must not land" in error for error in errors), errors)

    def test_non_fast_forward_is_rejected(self):
        base = self.commit("base")
        self.git("checkout", "-b", "diverged")
        new = self.commit("diverged loader feature")
        self.git("checkout", "main")
        old = self.commit("main loader feature")

        errors = family_gate.land(self.families, str(self.repo), old, new)

        self.assertIn(
            "non-fast-forward",
            "\n".join(errors),
        )
        self.assertNotEqual(old, base)

    def test_engine_hook_gates_u2_next_but_not_u2_wip(self):
        hook = Path(family_gate.ROOT / "scripts" / "engine-pre-push").read_text(encoding="utf-8")

        self.assertIn("refs/heads/u2/next", hook)
        case_line = next(line for line in hook.splitlines() if line.strip().startswith("refs/heads/"))
        self.assertNotIn("refs/heads/u2/wip", case_line)


if __name__ == "__main__":
    unittest.main()
