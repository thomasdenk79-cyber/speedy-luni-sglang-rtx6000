import os
import re
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "tools/hb-donor-build.sh"
RUN = ROOT / "container/run-hb-donor.sh"
LOCK = ROOT / "tools/hb-donor-requirements.lock"
WARMUP = ROOT / "tools/hb-donor-warmup.py"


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
        self.assertIn("MODEL_FILE_COUNT=419", run)
        self.assertIn("MODEL_BYTES=135253622894", run)
        self.assertIn("114a76dd33f6f5ba1f7422df0ec31c3a1b6b1e0acb577a63e8d9193030b441e8", run)
        self.assertIn("hb-donor-checkpoint.py", run)
        self.assertIn("checkpoint-manifest.json", run)

    def test_build_is_clean_frozen_and_resolved_manifest_checked(self):
        source = BUILD.read_text(encoding="utf-8")
        self.assertIn('status --porcelain --untracked-files=no', source)
        self.assertIn("refusing to reuse donor build state", source)
        self.assertIn('git -C "$TREE" archive "$SHA"', source)
        self.assertIn("resolved package mismatch", source)
        self.assertIn("requirements.lock", source)
        self.assertIn("383b913503e90574242dfa347b66c226a75fec6e1186a6e46aed29a7ee107f96", source)
        self.assertIn("donor dependency lock SHA mismatch", source)
        self.assertTrue(LOCK.stat().st_size > 0)

    def test_launcher_holds_gpu_lock_for_container_lifetime(self):
        source = RUN.read_text(encoding="utf-8")
        self.assertIn("authoritative executability check", source)
        self.assertIn('[ -L "$VENV/bin/python" ]', source)
        self.assertIn("flock -n 8", source)
        self.assertIn("--query-compute-apps", source)
        self.assertIn("GPU has active compute processes", source)
        self.assertIn("require_idle_gpu pre-launch", source)
        self.assertIn("require_idle_gpu post-lock", source)
        self.assertLess(
            source.index("require_idle_gpu pre-launch"),
            source.index("hb-donor-checkpoint.py"),
        )
        self.assertLess(
            source.index("require_idle_gpu post-lock"),
            source.index('podman run --name "$NAME"'),
        )
        self.assertIn("podman run --name", source)
        self.assertIn("8>&-", source)
        self.assertIn("container_state()", source)
        self.assertIn('state=$(podman inspect', source)
        self.assertIn('[ "$state" = false ] && break', source)
        self.assertIn("8>&8", source)
        self.assertIn("lock-keeper.pid", source)
        self.assertIn("cleanup_donor_background()", source)
        self.assertIn("trap cleanup_donor_background EXIT", source)
        self.assertIn("LOG_FID=$!", source)
        self.assertIn("KEEPER_PID=$!", source)
        self.assertIn("BOOT_COMPLETE=1", source)
        self.assertIn("MAX_TOTAL_TOKENS=1000000", source)
        self.assertIn("min_kv", source)
        self.assertIn("-ge 1000000", source)
        self.assertIn("log marker missing", source)
        self.assertIn("deadline=", source)
        self.assertIn("boot-health.log", source)
        self.assertIn("container-state-unknown", source)
        self.assertIn("boot-timeout", source)
        self.assertIn("kv-gate-container-not-running", source)
        self.assertIn("kv-gate-failed", source)
        self.assertIn("warmup-failed", source)
        self.assertIn('>"$RUNDIR/warmup.log" 2>&1', source)
        self.assertIn("--- warmup.log tail ---", source)
        self.assertIn("boot-failure.txt", source)
        self.assertIn('podman stop -t 30 "$NAME"', source)
        self.assertIn('podman rm -f "$NAME"', source)

    def test_failed_boot_cleans_background_helpers_but_success_keeps_lock_holder(self):
        source = RUN.read_text(encoding="utf-8")
        match = re.search(
            r"cleanup_donor_background\(\) \{.*?\n\}\n", source, re.DOTALL
        )
        self.assertIsNotNone(match)
        function = match.group(0)
        harness = f"""
kill() {{
  if [ "$1" = "-0" ]; then return 0; fi
  printf '%s\\n' "$1" >> "$KILL_LOG"
}}
podman() {{
  printf '%s\\n' "$*" >> "$PODMAN_LOG"
  return 0
}}
cleanup_donor_background() {{
{function.removeprefix("cleanup_donor_background() {\n").removesuffix("}\n")}
}}
NAME=test-donor
BOOT_COMPLETE=$1
KEEPER_PID=101
LOG_FID=102
KILL_LOG=$2
PODMAN_LOG=$3
cleanup_donor_background
"""
        with tempfile.TemporaryDirectory() as directory:
            failure_log = Path(directory) / "failure.log"
            success_log = Path(directory) / "success.log"
            failure_podman = Path(directory) / "failure-podman.log"
            success_podman = Path(directory) / "success-podman.log"
            success_log.touch()
            success_podman.touch()
            subprocess.run(
                [
                    "bash", "-c", harness, "test", "0", str(failure_log),
                    str(failure_podman),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            subprocess.run(
                [
                    "bash", "-c", harness, "test", "1", str(success_log),
                    str(success_podman),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                failure_log.read_text().split(), ["102", "101"]
            )
            self.assertEqual(
                failure_podman.read_text().splitlines(),
                ["stop -t 30 test-donor", "rm -f test-donor"],
            )
            self.assertTrue(success_log.exists())
            self.assertEqual(success_log.read_text(), "")
            self.assertEqual(success_podman.read_text(), "")

    def test_busy_gpu_check_is_scoped_to_target_device_and_stays_fail_closed(self):
        source = RUN.read_text(encoding="utf-8")
        match = re.search(
            r"TARGET_GPU_UUID=\$\{DEVICE#nvidia\.com/gpu=\}\n.*?\n\}\n",
            source,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        snippet = match.group(0)
        harness = f"""
set -u
PATH="$1:$PATH"
DEVICE="$2"
{snippet}
gpu_compute_apps
"""
        with tempfile.TemporaryDirectory() as directory:
            fake_bin = Path(directory) / "bin"
            fake_bin.mkdir()
            smi = fake_bin / "nvidia-smi"
            smi.write_text(
                "#!/bin/sh\n"
                'if [ -n "${FAKE_SMI_FAIL:-}" ]; then echo smi-error >&2; exit 1; fi\n'
                "printf 'GPU-other, 111, strata-server, 11206\\n"
                "GPU-target, 222, stale-donor, 100\\n'\n",
                encoding="utf-8",
            )
            smi.chmod(0o700)

            def run(device, fail=False):
                env = dict(os.environ)
                if fail:
                    env["FAKE_SMI_FAIL"] = "1"
                return subprocess.run(
                    ["bash", "-c", harness, "test", str(fake_bin), device],
                    check=False,
                    capture_output=True,
                    text=True,
                    env=env,
                )

            scoped = run("nvidia.com/gpu=GPU-target")
            self.assertEqual(scoped.returncode, 0, scoped.stderr)
            self.assertEqual(
                scoped.stdout.splitlines(), ["GPU-target, 222, stale-donor, 100"]
            )

            unparsable = run("nvidia.com/gpu=0")
            self.assertEqual(unparsable.returncode, 0, unparsable.stderr)
            self.assertEqual(
                unparsable.stdout.splitlines(),
                [
                    "GPU-other, 111, strata-server, 11206",
                    "GPU-target, 222, stale-donor, 100",
                ],
            )

            failed = run("nvidia.com/gpu=GPU-target", fail=True)
            self.assertNotEqual(failed.returncode, 0)
            self.assertEqual(failed.stdout, "")

    def test_launcher_requires_warm_decode_at_c1_and_c4(self):
        source = RUN.read_text(encoding="utf-8")
        self.assertIn("resolved profile mismatch", source)
        self.assertIn('"--max-total-tokens": "1000000"', source)
        self.assertIn('"--hicache-size": "32"', source)
        self.assertIn('"--mem-fraction-static": "0.99"', source)
        self.assertEqual(source.count("-e WA_MEM_FRACTION=0.99"), 2)
        self.assertEqual(source.count("-e MEM_FRACTION=0.99"), 2)
        self.assertIn("hb-donor-warmup.py", source)
        self.assertIn("--expect-model flash-next", source)
        self.assertIn('--timeout "${HB_WARMUP_TIMEOUT:-1800}"', source)
        warmup = WARMUP.read_text(encoding="utf-8")
        self.assertIn("MAX_TOKENS = 8", warmup)
        self.assertIn("empty text", warmup)
        self.assertIn("max_workers=4", warmup)
        self.assertIn('"c1": c1', warmup)
        self.assertIn('"c4": c4', warmup)

    def test_launcher_rejects_control_profile_overrides(self):
        cases = (
            ({"HB_EXPECT_SHA": "0" * 40}, "HB_EXPECT_SHA must equal"),
            ({"HB_EXTRA_ARGS": "--foo"}, "HB_EXTRA_ARGS is not allowed"),
            ({"HB_HICACHE_GB": "16"}, "HB_HICACHE_GB must equal 32"),
            ({"HB_WA_MEM_FRACTION": "0.98"}, "HB_WA_MEM_FRACTION must equal 0.99"),
            ({"HB_MODEL": "/tmp/wrong"}, "HB_MODEL must equal"),
            ({"HB_MODEL_REV": "0" * 40}, "HB_MODEL_REV must equal"),
        )
        for override, marker in cases:
            with self.subTest(marker=marker):
                env = os.environ.copy()
                env.update(override)
                result = subprocess.run(
                    [str(RUN)], cwd=ROOT, env=env, capture_output=True, text=True,
                    timeout=10, check=False,
                )
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(marker, result.stderr)

    def test_launcher_rejects_wrong_donor_sha_without_modifying_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "git"
            fake.write_text(
                "#!/bin/sh\n"
                "case \"$*\" in\n"
                "  *\" rev-parse HEAD\"*) printf '%040d\\n' 0 ;;\n"
                "  *\" status --porcelain --untracked-files=no\"*) exit 0 ;;\n"
                "  *) exit 64 ;;\n"
                "esac\n",
                encoding="utf-8",
            )
            fake.chmod(0o700)
            env = os.environ.copy()
            env["PATH"] = f"{tmp}:{env['PATH']}"
            result = subprocess.run(
                [str(RUN)], cwd=ROOT, env=env, capture_output=True, text=True,
                timeout=10, check=False,
            )
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("donor SHA must equal", result.stderr)

    def test_scripts_are_executable(self):
        for path in (BUILD, RUN, WARMUP):
            self.assertTrue(path.stat().st_mode & stat.S_IXUSR, path)


if __name__ == "__main__":
    unittest.main()
