import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "tools" / "acc_eval.py"
SPEC = importlib.util.spec_from_file_location("acc_eval", MODULE_PATH)
ACC = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ACC)


def inspected(*, env_sha=None):
    env = ["SPEEDY_ENGINE=test"]
    if env_sha is not None:
        env.append(f"SGLANG_ENGINE_SHA={env_sha}")
    return {
        "Mounts": [{"Source": "/live/engine", "Destination": "/opt/sglang"}],
        "Config": {"Env": env},
    }


class ContainerEngineIdentityTest(unittest.TestCase):
    def test_prefers_live_mount_over_default_path(self):
        expected = "ba68" * 10
        identity = ACC.container_engine_identity(
            inspected(),
            sha_resolver=lambda path: expected if path == "/live/engine" else None,
        )

        self.assertEqual(
            identity,
            {
                "engine_source": "/live/engine",
                "engine_sha": expected,
                "engine_sha_source": "mount",
            },
        )

    def test_checks_launcher_sha_against_mount(self):
        expected = "ba68" * 10
        identity = ACC.container_engine_identity(
            inspected(env_sha=expected),
            sha_resolver=lambda _: expected,
        )

        self.assertEqual(identity["engine_sha"], expected)
        self.assertEqual(identity["engine_sha_source"], "SGLANG_ENGINE_SHA")

    def test_rejects_stale_launcher_sha(self):
        with self.assertRaisesRegex(RuntimeError, "container engine identity mismatch"):
            ACC.container_engine_identity(
                inspected(env_sha="a05" * 13 + "a"),
                sha_resolver=lambda _: "ba68" * 10,
            )

    def test_rejects_unresolvable_live_mount_even_with_env_sha(self):
        with self.assertRaisesRegex(RuntimeError, "cannot resolve engine SHA"):
            ACC.container_engine_identity(
                inspected(env_sha="ba68" * 10),
                sha_resolver=lambda _: None,
            )

    def test_rejects_missing_sglang_mount(self):
        data = {"Mounts": [], "Config": {"Env": ["SGLANG_ENGINE_SHA=abc"]}}
        with self.assertRaisesRegex(RuntimeError, "missing /opt/sglang mount"):
            ACC.container_engine_identity(data, sha_resolver=lambda _: "abc")

    def test_rejects_dirty_mount_sha_resolver(self):
        def dirty(_):
            raise RuntimeError("live engine mount is dirty")

        with self.assertRaisesRegex(RuntimeError, "live engine mount is dirty"):
            ACC.container_engine_identity(inspected(), sha_resolver=dirty)

    def test_git_runtime_sha_rejects_dirty_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "-q", tmp], check=True)
            subprocess.run(["git", "-C", tmp, "config", "user.name", "Test"], check=True)
            subprocess.run(["git", "-C", tmp, "config", "user.email", "test@example.invalid"], check=True)
            Path(tmp, "tracked.txt").write_text("one\n", encoding="utf-8")
            subprocess.run(["git", "-C", tmp, "add", "tracked.txt"], check=True)
            subprocess.run(["git", "-C", tmp, "commit", "-qm", "initial"], check=True)
            Path(tmp, "tracked.txt").write_text("two\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "live engine mount is dirty"):
                ACC.git_runtime_sha(tmp)

    def test_rejects_failed_inspection_for_declared_container(self):
        with self.assertRaisesRegex(RuntimeError, "cannot inspect declared live container"):
            ACC.resolve_live_engine_identity("speedy-prod", None)

    def test_explicit_remote_run_may_skip_container_identity(self):
        self.assertIsNone(ACC.resolve_live_engine_identity("", None))

    def test_handles_non_podman_identity_helper(self):
        self.assertIsNone(ACC.container_engine_identity(None))


if __name__ == "__main__":
    unittest.main()
