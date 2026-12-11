import hashlib
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("prov_modules", ROOT / "tools" / "prov_modules.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class TestProvModules(unittest.TestCase):
    def test_parse_relevant_loaded_modules_only(self):
        maps = """\
7f00-7f01 r-xp 0 00:00 1 /usr/lib/libc.so.6
7f02-7f03 r-xp 0 00:00 2 /srv/cache/triton/kernel.so
7f04-7f05 r-xp 0 00:00 3 /opt/speedy/venv/lib/python3.12/site-packages/_yaml.so
7f06-7f07 r-xp 0 00:00 4 /opt/sglang/build/sm120_lowm_moe.so (deleted)
7f08-7f09 rw-p 0 00:00 5 [heap]
"""
        self.assertEqual(
            MODULE.parse_mapped_files(maps),
            ["/opt/sglang/build/sm120_lowm_moe.so", "/srv/cache/triton/kernel.so"],
        )
        deleted = MODULE.parse_mapped_entries(maps)[0]
        self.assertTrue(deleted["deleted"])
        self.assertTrue(MODULE.is_ephemeral_deleted_export("/srv/llm-cache/speedy/u2/x/tmp/a/exported.so"))
        self.assertFalse(MODULE.is_ephemeral_deleted_export("/opt/sglang/build/kernel.so"))

    def test_container_absolute_path_is_resolved_through_process_root(self):
        self.assertEqual(
            MODULE.process_root_path(123, "/opt/sglang/build/kernel.so"),
            Path("/proc/123/root/opt/sglang/build/kernel.so"),
        )

    def test_file_snapshot_hashes_and_identifies_one_open_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kernel.so"
            path.write_bytes(b"kernel bytes")
            result = MODULE.file_snapshot(path)
            stat = path.stat()
            self.assertEqual(result["sha256"], hashlib.sha256(b"kernel bytes").hexdigest())
            self.assertEqual((result["device"], result["inode"], result["size"]), (stat.st_dev, stat.st_ino, stat.st_size))

    def test_unconfigured_stock_route_is_explicitly_absent(self):
        original_descendants = MODULE.descendants
        try:
            MODULE.descendants = lambda _pid: []
            result = MODULE.snapshot(123, "")
            self.assertIsNone(result["configured_lowm_so"])
            self.assertFalse(result["configured_lowm_so_loaded"])
            self.assertIn("no live process tree found for root PID 123", result["errors"])
        finally:
            MODULE.descendants = original_descendants

    def test_configured_lowm_must_be_observed_loaded(self):
        original_descendants = MODULE.descendants
        try:
            MODULE.descendants = lambda _pid: []
            result = MODULE.snapshot(123, "/cache/lowm.so")
            self.assertFalse(result["configured_lowm_so_loaded"])
            self.assertTrue(
                any("configured LOWM module cannot be resolved" in error for error in result["errors"])
            )
        finally:
            MODULE.descendants = original_descendants


if __name__ == "__main__":
    unittest.main()
