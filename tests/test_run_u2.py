import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "container/run-u2.sh"

# Test-only image identity. Production identity is never hardcoded in the script:
# run-u2.sh reads it from the versioned deploy manifest
# (container/deploy/u2-image-manifest.json, owner decision B 2026-12-15).
TEST_IMAGE_ID = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
TEST_IMAGE_TAG = "localhost/speedy-sglang-base:test00000"
TEST_MODEL_SOURCE = "nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300"

FAKE_PODMAN = """#!/usr/bin/env python3
import json
import os
import sys
args = sys.argv[1:]
if args[:2] == ["image", "inspect"]:
    print("sha256:" + os.environ["SPEEDY_TEST_IMAGE_ID"])
    raise SystemExit(0)
if not args or args[0] != "run":
    raise SystemExit(0)
env = {}
for index, value in enumerate(args):
    if value == "-e" and index + 1 < len(args):
        name, separator, item = args[index + 1].partition("=")
        env[name] = item if separator else os.environ.get(name, "")
print(json.dumps({"argv": args, "env": env}))
"""


def write_fixtures(tmp: Path):
    """Hermetic deploy manifest (test identity) + model dir with provenance .source."""
    manifest = tmp / "deploy-manifest.json"
    manifest.write_text(json.dumps({
        "schema": "speedy-deploy-image-manifest/1",
        "current": {"image_tag": TEST_IMAGE_TAG, "image_id_full": TEST_IMAGE_ID},
        "historical_original": {"image_id_full": "1" * 64},
    }), encoding="utf-8")
    model = tmp / "model"
    model.mkdir()
    (model / ".source").write_text(TEST_MODEL_SOURCE, encoding="utf-8")
    return manifest, model


class RunU2ContractTests(unittest.TestCase):
    def _base_env(self, tmp: str, engine: str = "/srv/community-repos/speedy-wt/U2"):
        manifest, model = write_fixtures(Path(tmp))
        env = os.environ.copy()
        for key in [k for k in env if k.startswith("SPEEDY_")]:
            env.pop(key)
        env.pop("FLASH_NEXT_ADMIN_API_KEY", None)
        env.update(
            PATH=f"{tmp}:{os.environ['PATH']}",
            SPEEDY_ENGINE=engine,
            SPEEDY_MODEL=str(model),
            SPEEDY_EXPECT_MODEL=str(model),
            SPEEDY_DEPLOY_MANIFEST=str(manifest),
            SPEEDY_TEST_IMAGE_ID=TEST_IMAGE_ID,
        )
        return env

    def test_script_has_pinned_runtime_identity_and_no_duplicate_launch_flags(self):
        source = SCRIPT.read_text(encoding="utf-8")
        # Identity is centralized in the deploy manifest; no hardcoded image id.
        self.assertNotIn("13a05020f335", source)
        self.assertIn("DEPLOY_MANIFEST", source)
        self.assertIn("container/deploy/u2-image-manifest.json", source)
        self.assertIn("SPEEDY_DEPLOY_IMAGE_ID", source)
        self.assertIn("PORT=30000", source)
        self.assertIn('NAME=${SPEEDY_NAME:-speedy-prod}', source)
        self.assertIn('/srv/llm-cache/speedy/u2/$SHA', source)
        self.assertNotIn('SGLANG_DONOR_SM120_SWIGLU=1', source)
        self.assertNotIn('--mem-fraction-static', source)
        self.assertNotIn('--cuda-graph-bs-decode', source)
        self.assertIn('podman logs --timestamps -f "$NAME" 9>&-', source)
        self.assertIn('77039051b0be921788dc2784ec41423b558878ec', source)
        self.assertIn('provision_and_probe_cake', source)
        self.assertIn('.cake-stage.XXXXXX', source)
        self.assertIn('--src /opt/flashinfer --out /cake-stage', source)
        self.assertNotIn('--flashinfer /opt/flashinfer --out /cake-stage', source)
        self.assertIn('cake-manifest.json', source)
        self.assertIn('tvm_ffi.load_module', source)
        self.assertIn('cake_decode.load_cake()', source)
        mode = SCRIPT.stat().st_mode
        self.assertTrue(mode & stat.S_IXUSR)

    def test_print_mode_uses_only_the_pinned_exact_profile_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "podman"
            fake.write_text(FAKE_PODMAN, encoding="utf-8")
            fake.chmod(0o700)
            env = self._base_env(tmp)
            result = subprocess.run(
                [str(SCRIPT), "--print"],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        printed = json.loads(result.stdout)
        env = printed["env"]
        engine_sha = subprocess.run(
            ["git", "-C", "/srv/community-repos/speedy-wt/U2", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        expected = {
            "SGLANG_ENGINE_SHA": engine_sha,
            "SGLANG_TRITON_PRELOAD_RECORD": "1",
            "SGLANG_TRITON_PRELOAD_MANIFEST": (
                f"/srv/llm-cache/speedy/u2/{engine_sha[:12]}/triton-preload.jsonl"
            ),
            "FLASH_NEXT_EDITION": "normal",
            "OEA": "0",
            "SGLANG_MOE_PRUNE_SINGLETON_TAU": "0",
            "SGLANG_MOE_PRUNE_IN_PROLOGUE": "0",
            "SGLANG_GDN_QKVZ_NVFP4": "0",
            "SGLANG_HC_MIX2_FP8": "0",
            "SGLANG_HC_MIX2": "0",
            "SGLANG_LMHEAD_NVFP4": "0",
            "SGLANG_DONOR_SM120_SWIGLU": "0",
            "SGLANG_SM120_LOWM_MOE": "0",
            "SGLANG_SM120_LOWM_MOE_SO": "",
            "SGLANG_SM120_MOE_PERSISTENT": "0",
            "SGLANG_SM120_MOE_PERSISTENT_MAX_M": "8",
            "SGLANG_SM120_MOE_V3": "0",
            "SGLANG_SM120_MOE_V3_MIN_M": "16",
            "SGLANG_CUTE_DSL_PERSIST": "1",
            "FLASH_NEXT_HICACHE_GB": "0",
            "FLASH_NEXT_CHUNK": "8192",
            "MAX_TOTAL_TOKENS": "",
            "SGLANG_MTP_EMBED_TABLE": "1",
            "WA_MEM_FRACTION": "0.92",
            "DISPLAY_RESERVE_GB": "0",
            "GPU_MEMORY_GB": "95.6",
        }
        for name, value in expected.items():
            self.assertEqual(env.get(name), value, name)

    def test_print_mode_forwards_owner_high_fraction_kv_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "podman"
            fake.write_text(FAKE_PODMAN, encoding="utf-8")
            fake.chmod(0o700)
            env = self._base_env(tmp)
            env.update(
                SPEEDY_WA_MEM_FRACTION="0.92",
                SPEEDY_DISPLAY_RESERVE_GB="0",
                SPEEDY_MAX_TOTAL_TOKENS="1400000",
                SPEEDY_PREFILL_CHUNK="4096",
                SPEEDY_MTP_EMBED_TABLE="0",
            )
            result = subprocess.run(
                [str(SCRIPT), "--print"], cwd=ROOT, env=env,
                capture_output=True, text=True, timeout=15, check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        forwarded = json.loads(result.stdout)["env"]
        self.assertEqual(forwarded["WA_MEM_FRACTION"], "0.92")
        self.assertEqual(forwarded["DISPLAY_RESERVE_GB"], "0")
        self.assertEqual(forwarded["MAX_TOTAL_TOKENS"], "1400000")
        self.assertEqual(forwarded["FLASH_NEXT_CHUNK"], "4096")
        self.assertEqual(forwarded["SGLANG_MTP_EMBED_TABLE"], "0")

    def test_print_mode_forwards_v5_opt_in_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "podman"
            fake.write_text(FAKE_PODMAN, encoding="utf-8")
            fake.chmod(0o700)
            extension = Path(tmp) / "sm120_lowm_moe.so"
            extension.write_bytes(b"test")
            env = self._base_env(tmp)
            env.update(
                SPEEDY_SM120_LOWM_MOE="1",
                SPEEDY_SM120_LOWM_MOE_SO=str(extension),
                SPEEDY_SM120_MOE_PERSISTENT="1",
                SPEEDY_SM120_MOE_PERSISTENT_MAX_M="4",
                SPEEDY_SM120_MOE_V3="1",
                SPEEDY_SM120_MOE_V3_MIN_M="32",
            )
            result = subprocess.run(
                [str(SCRIPT), "--print"], cwd=ROOT, env=env,
                capture_output=True, text=True, timeout=15, check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        forwarded = json.loads(result.stdout)["env"]
        self.assertEqual(forwarded["SGLANG_SM120_LOWM_MOE"], "1")
        self.assertEqual(forwarded["SGLANG_SM120_LOWM_MOE_SO"], str(extension))
        self.assertEqual(forwarded["SGLANG_SM120_MOE_PERSISTENT"], "1")
        self.assertEqual(forwarded["SGLANG_SM120_MOE_PERSISTENT_MAX_M"], "4")
        self.assertEqual(forwarded["SGLANG_SM120_MOE_V3"], "1")
        self.assertEqual(forwarded["SGLANG_SM120_MOE_V3_MIN_M"], "32")

    def test_print_mode_inherits_admin_key_without_cli_exposure(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "podman"
            fake.write_text(FAKE_PODMAN, encoding="utf-8")
            fake.chmod(0o700)
            env = self._base_env(tmp)
            env["SGLANG_ADMIN_API_KEY"] = "test-admin-key"
            result = subprocess.run(
                [str(SCRIPT), "--print"],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        printed = json.loads(result.stdout)
        self.assertEqual(printed["env"].get("SGLANG_ADMIN_API_KEY"), "test-admin-key")
        self.assertNotIn("test-admin-key", " ".join(printed["argv"]))

    def test_print_mode_rejects_obsolete_admin_key_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "podman"
            fake.write_text(FAKE_PODMAN, encoding="utf-8")
            fake.chmod(0o700)
            env = self._base_env(tmp)
            env["FLASH_NEXT_ADMIN_API_KEY"] = "test-admin-key"
            result = subprocess.run(
                [str(SCRIPT), "--print"],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("export SGLANG_ADMIN_API_KEY instead", result.stderr)
        self.assertNotIn("test-admin-key", result.stderr)

    def test_boot_timeout_defaults_to_one_hour_and_remains_overrideable(self):
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn('${SPEEDY_BOOT_TIMEOUT:-3600}', text)

    def _boot_without_matching_sha(self, expect):
        with tempfile.TemporaryDirectory() as tmp:
            calls = Path(tmp) / "calls"
            fake = Path(tmp) / "podman"
            fake.write_text(
                FAKE_PODMAN.replace(
                    "args = sys.argv[1:]",
                    f"args = sys.argv[1:]\nopen({str(calls)!r}, 'a').write(' '.join(args) + '\\n')",
                ),
                encoding="utf-8",
            )
            fake.chmod(0o700)
            env = self._base_env(tmp, engine=str(ROOT))
            if expect is not None:
                env["SPEEDY_EXPECT_SHA"] = expect
            result = subprocess.run(
                [str(SCRIPT)], cwd=ROOT, env=env, capture_output=True,
                text=True, timeout=15, check=False,
            )
            seen = calls.read_text(encoding="utf-8") if calls.exists() else ""
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("SPEEDY_EXPECT_SHA", result.stderr)
        self.assertNotIn("run ", seen)

    def test_boot_requires_expected_full_sha(self):
        self._boot_without_matching_sha(None)

    def test_boot_refuses_short_or_wrong_sha(self):
        head = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        self._boot_without_matching_sha(head[:12])
        self._boot_without_matching_sha("0" * 40)

    def _boot_with_manifest_mutated(self, mutate):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "podman"
            fake.write_text(FAKE_PODMAN, encoding="utf-8")
            fake.chmod(0o700)
            env = self._base_env(tmp, engine=str(ROOT))
            manifest = Path(env["SPEEDY_DEPLOY_MANIFEST"])
            data = json.loads(manifest.read_text(encoding="utf-8"))
            mutate(data)
            manifest.write_text(json.dumps(data), encoding="utf-8")
            result = subprocess.run(
                [str(SCRIPT)], cwd=ROOT, env=env, capture_output=True,
                text=True, timeout=15, check=False,
            )
        return result

    def test_boot_refuses_unverified_deploy_manifest(self):
        # current.image_id_full=null -> unverified -> hard abort, no fallback
        result = self._boot_with_manifest_mutated(
            lambda d: d["current"].__setitem__("image_id_full", None))
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("no verified image identity", result.stderr)

    def test_boot_refuses_wrong_schema(self):
        result = self._boot_with_manifest_mutated(
            lambda d: d.__setitem__("schema", "other/1"))
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("schema mismatch", result.stderr)

    def test_boot_refuses_hostile_image_tag(self):
        # Leading dash must never reach podman as the image argument.
        result = self._boot_with_manifest_mutated(
            lambda d: d["current"].__setitem__("image_tag", "--rm=evil"))
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("invalid after read", result.stderr)


if __name__ == "__main__":
    unittest.main()
