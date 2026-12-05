import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("u2_boot_tsv", ROOT / "tools/u2_boot_tsv.py")
boot = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(boot)


SUCCESS_LOG = """\
2026-12-05T10:00:01.000Z [sglang-front] pid=11 seconds=0.100000 phase=server_args_done
2026-12-05T10:00:04.000Z Load weight begin. avail mem=10 GB
2026-12-05T10:00:05.000Z Load weight begin. avail mem=9 GB
2026-12-05T10:00:06.000Z max_total_num_tokens=100
2026-12-05T10:00:07.000Z Capture cuda graph begin
2026-12-05T10:00:08.000Z The server is fired up and ready to roll!
2026-12-05T10:00:09.000Z [u2-first-inference] request=1 latency_s=0.2
"""

FAILURE_LOG = """\
2026-12-05T10:00:01.000Z [sglang-front] pid=11 seconds=0.100000 phase=launcher_imports_done
2026-12-05T10:00:04.000Z Load weight begin. avail mem=10 GB
"""


class BootTsvTests(unittest.TestCase):
    def setUp(self):
        self.launch = boot.parse_time("2026-12-05T10:00:00Z")

    def test_success_normalizes_all_required_phases(self):
        rows = boot.extract_rows(SUCCESS_LOG, self.launch, {})
        by_phase = {row["phase"]: row for row in rows}
        self.assertEqual(
            set(by_phase),
            {
                "launch",
                "server-args",
                "target-load",
                "draft-load",
                "kv-alloc",
                "graph-capture",
                "http-ready",
                "first-inference",
            },
        )
        self.assertEqual(by_phase["launch"]["elapsed_s"], "0.000000")
        self.assertEqual(by_phase["server-args"]["elapsed_s"], "1.000000")
        self.assertEqual(by_phase["first-inference"]["elapsed_s"], "9.000000")
        elapsed = [float(row["elapsed_s"]) for row in rows]
        self.assertEqual(elapsed, sorted(elapsed))

    def test_second_weight_load_is_distinct_draft_phase(self):
        rows = boot.extract_rows(SUCCESS_LOG, self.launch, {})
        self.assertEqual(sum(row["phase"] == "target-load" for row in rows), 1)
        draft = [row for row in rows if row["phase"] == "draft-load"]
        self.assertEqual(len(draft), 1)
        self.assertEqual(draft[0]["elapsed_s"], "5.000000")

    def test_failure_keeps_inspect_exit_and_oom_state(self):
        inspect = {"State": {"ExitCode": 137, "OOMKilled": True}}
        rows = boot.extract_rows(FAILURE_LOG, self.launch, inspect)
        self.assertTrue(rows)
        self.assertTrue(all(row["exit_code"] == 137 for row in rows))
        self.assertTrue(all(row["oom_killed"] == "true" for row in rows))
        self.assertIn("launcher-imports", {row["phase"] for row in rows})

    def test_child_pid_is_preserved_and_unknown_lines_are_ignored(self):
        log = """2026-12-05T10:00:03Z [sglang-front] pid=11 seconds=2 phase=spawn_scheduler child_pid=99
noise
"""
        rows = boot.extract_rows(log, self.launch, {})
        row = next(item for item in rows if item["phase"] == "spawn_scheduler")
        self.assertEqual(row["pid"], "11")
        self.assertEqual(row["child_pid"], "99")

    def test_cli_writes_header_and_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = root / "server.log"
            inspect = root / "inspect.json"
            output = root / "boot.tsv"
            log.write_text(SUCCESS_LOG, encoding="utf-8")
            inspect.write_text(json.dumps({"State": {"ExitCode": 0}}), encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools/u2_boot_tsv.py"),
                    "--log", str(log),
                    "--launch-time", "2026-12-05T10:00:00Z",
                    "--inspect-json", str(inspect),
                    "--output", str(output),
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            text = output.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("phase\telapsed_s"))
            self.assertIn("draft-load\t", text)


if __name__ == "__main__":
    unittest.main()
