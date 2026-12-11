import stat
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "tools/hb-donor-build.sh"
RUN = ROOT / "container/run-hb-donor.sh"
LOCK = ROOT / "tools/hb-donor-requirements.lock"


class HbDonorControlTests(unittest.TestCase):
    def test_pinned_donor_runtime_identity_is_fail_closed(self):
        build = BUILD.read_text(encoding="utf-8")
        run = RUN.read_text(encoding="utf-8")
        for source in (build, run):
            self.assertIn("31d982ca5e5252ea49348dabae8688f663aa30fb", source)
            self.assertIn("13a05020f335f5633be2da5b59b53bf73af6f111d4444e2909019ae0e6ebffc8", source)
            self.assertIn("sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a", source)
        self.assertIn("HB_EXTRA_ARGS is not allowed", run)
        self.assertIn("7b719225242aacd3dbd3f9407468c2ee9a9d2594", run)
        self.assertIn("donor model download is incomplete", run)
        self.assertIn("donor model has broken symlinks", run)
        self.assertIn("donor model revision mismatch", run)

    def test_build_is_clean_frozen_and_resolved_manifest_checked(self):
        source = BUILD.read_text(encoding="utf-8")
        self.assertIn('status --porcelain --untracked-files=no', source)
        self.assertIn("refusing to reuse donor build state", source)
        self.assertIn('git -C "$TREE" archive "$SHA"', source)
        self.assertIn("resolved package mismatch", source)
        self.assertIn("requirements.lock", source)
        self.assertTrue(LOCK.stat().st_size > 0)

    def test_launcher_holds_gpu_lock_for_container_lifetime(self):
        source = RUN.read_text(encoding="utf-8")
        self.assertIn("flock -n 8", source)
        self.assertIn("podman run --name", source)
        self.assertIn("8>&-", source)
        self.assertIn("while podman inspect", source)
        self.assertIn("8>&8", source)
        self.assertIn("lock-keeper.pid", source)
        self.assertIn("MAX_TOTAL_TOKENS=1000000", source)
        self.assertIn("min_kv", source)
        self.assertIn("-ge 1000000", source)
        self.assertIn("log marker missing", source)
        self.assertIn("deadline=", source)

    def test_scripts_are_executable(self):
        for path in (BUILD, RUN):
            self.assertTrue(path.stat().st_mode & stat.S_IXUSR, path)


if __name__ == "__main__":
    unittest.main()
