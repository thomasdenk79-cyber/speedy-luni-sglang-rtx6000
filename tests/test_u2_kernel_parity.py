import gzip
import importlib.util
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "u2_kernel_parity", ROOT / "tools" / "u2_kernel_parity.py"
)
PARITY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PARITY)


def write_trace(path: Path, kernels, *, steps=0, trace_events=None):
    events = [{"ph": "M", "name": "metadata"}]
    for _ in range(steps):
        events.append(
            {
                "ph": "X",
                "cat": "kernel",
                "name": "_qsa_draft_graph_metadata_kernel",
                "dur": 1,
                "ts": len(events),
            }
        )
    for name, calls, duration in kernels:
        events.extend(
            {
                "ph": "X",
                "cat": "kernel",
                "name": name,
                "dur": duration,
                "ts": 2 if steps else len(events) + i,
            }
            for i in range(calls)
        )
    if trace_events is not None:
        events = trace_events
    with gzip.open(path, "wt", encoding="utf-8") as stream:
        json.dump(
            {
                "traceEvents": events,
                "record_shapes": 1,
                "traceName": f"/srv/llm-cache/speedy/u2/aaaaaaaaaaaa/tmp/trace.json",
            },
            stream,
        )


def write_identity(trace: Path, *, sha="aaaaaaaaaaaa", routes=None, **updates):
    digest = PARITY._sha256(str(trace))
    payload = {
        "trace_sha256": digest,
        "sha": sha,
        "phase": "C1",
        "steps": 60,
        "execution": "graph",
        "shapes": "batch=1,width<=8",
        "work": "60-spec-steps",
        "routes": routes or {"kernel": 1},
    }
    payload.update(updates)
    path = Path(str(trace) + ".identity.json")
    path.write_text(json.dumps(payload))
    return path


class KernelParityTests(unittest.TestCase):
    def test_empty_trace_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "empty.json.gz"
            write_trace(path, [])
            with self.assertRaisesRegex(ValueError, "0 kernel calls"):
                PARITY.load(str(path))

    def test_directory_requires_exactly_one_trace(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_trace(root / "a.json.gz", [("kernel", 1, 1.0)])
            write_trace(root / "b.json.gz", [("kernel", 1, 1.0)])
            with self.assertRaisesRegex(ValueError, "found 2"):
                PARITY.load(str(root))

    def test_generated_cutlass_tactics_share_only_scoped_family(self):
        ref = "_ZN7cutlass53DeviceGemmMxfp8GemmSm120128_32true"
        cand = "_ZN7cutlass54DeviceGemmMxfp8GemmSm120128_64false"
        self.assertEqual(PARITY.norm(ref), "cutlass:mxfp8-gemm-sm120")
        self.assertEqual(PARITY.norm(ref), PARITY.norm(cand))
        self.assertNotEqual(
            PARITY.norm("aten::add<float>"), PARITY.norm("aten::add<double>")
        )
        self.assertNotEqual(
            PARITY.norm("custom_a_0123456789abcdef"),
            PARITY.norm("custom_b_0123456789abcdef"),
        )
        self.assertEqual(
            PARITY.norm("kernel_cake_qsa_nvfp4_0123456789abcdefabcd"),
            "kernel_cake_qsa_nvfp4",
        )

    def test_nonzero_route_collapse_at_threshold_is_failure(self):
        ref = {"router": [100, 10_000.0]}
        cand = {"router": [10, 1_000.0]}
        failures, lines = PARITY.compare(
            ref, cand, min_ms=2.0, min_call_ratio=0.1
        )
        self.assertEqual(failures, 1)
        self.assertTrue(any("RARER" in line for line in lines))

    def test_unexpected_kernel_is_failure(self):
        ref = {"known": [10, 10_000.0]}
        cand = {"known": [10, 10_000.0], "new": [1, 5_000.0]}
        failures, lines = PARITY.compare(
            ref, cand, min_ms=2.0, min_call_ratio=0.95
        )
        self.assertEqual(failures, 1)
        self.assertTrue(any("NEW" in line for line in lines))

    def test_nonfinite_negative_and_bad_event_fail_closed(self):
        for duration in (math.nan, math.inf, -1, 10**1000):
            with (
                self.subTest(duration=duration),
                tempfile.TemporaryDirectory() as directory,
            ):
                path = Path(directory) / "bad.json.gz"
                write_trace(path, [("kernel", 1, duration)])
                with self.assertRaisesRegex(ValueError, "timing"):
                    PARITY.load(str(path))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json.gz"
            write_trace(path, [("kernel", 2, 1e308)])
            with self.assertRaisesRegex(ValueError, "overflows"):
                PARITY.load(str(path))

            write_trace(path, [("kernel-a", 1, 1e308), ("kernel-b", 1, 1e308)])
            with self.assertRaisesRegex(ValueError, "global kernel busy"):
                PARITY.load(str(path))

            path = Path(directory) / "bad.json.gz"
            write_trace(path, [], trace_events=[1])
            with self.assertRaisesRegex(ValueError, "not an object"):
                PARITY.load(str(path))

    def test_cpu_events_cannot_supply_step_markers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "spoofed.json.gz"
            events = [
                {
                    "ph": "X",
                    "cat": "cpu_op",
                    "name": "_qsa_draft_graph_metadata_kernel",
                    "dur": 1,
                    "ts": index,
                }
                for index in range(60)
            ]
            events.append(
                {"ph": "X", "cat": "kernel", "name": "kernel", "dur": 1, "ts": 60}
            )
            write_trace(path, [], trace_events=events)
            self.assertEqual(PARITY.load(str(path)).metadata["steps"], 0)

    def test_truncated_gzip_is_clean_value_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "broken.json.gz"
            path.write_bytes(b"\x1f\x8b\x08")
            with self.assertRaises(ValueError):
                PARITY.load(str(path))

    def test_identity_binds_hash_steps_shape_work_and_routes(self):
        with tempfile.TemporaryDirectory() as directory:
            ref_path = Path(directory) / "ref.json.gz"
            cand_path = Path(directory) / "cand.json.gz"
            write_trace(ref_path, [("kernel", 1, 10)], steps=60)
            write_trace(cand_path, [("kernel", 1, 10)], steps=60)
            write_identity(ref_path)
            write_identity(cand_path)
            ref, cand = PARITY.load(str(ref_path)), PARITY.load(str(cand_path))
            ref_meta = PARITY.load_identity(ref)
            cand_meta = PARITY.load_identity(cand)
            PARITY.validate_pair(ref, cand, ref_meta, cand_meta)
            cand_meta["work"] = "59-steps"
            with self.assertRaisesRegex(ValueError, "work"):
                PARITY.validate_pair(ref, cand, ref_meta, cand_meta)
            cand_meta["work"] = ref_meta["work"]
            cand_meta["routes"] = {"other": 1}
            with self.assertRaisesRegex(ValueError, "route sets"):
                PARITY.validate_pair(ref, cand, ref_meta, cand_meta)

    def test_partial_trace_and_wrong_route_fail_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "partial.json.gz"
            write_trace(path, [("kernel", 1, 10)], steps=59)
            identity = write_identity(path)
            inventory = PARITY.load(str(path))
            with self.assertRaisesRegex(ValueError, "exactly 60"):
                PARITY.load_identity(inventory, str(identity))

            write_trace(path, [("kernel", 1, 10)], steps=60)
            identity = write_identity(path, routes={"router": 1})
            with self.assertRaisesRegex(ValueError, "route"):
                PARITY.load_identity(PARITY.load(str(path)), str(identity))

    def test_unscoped_normalization_collision_fails_pair(self):
        one = PARITY.Inventory({"x": [1, 1]}, path="one")
        one.collisions = {"x": ["x-a", "x-b"]}
        one.metadata = {"record_shapes": 1}
        with self.assertRaisesRegex(ValueError, "collisions"):
            PARITY.validate_pair(one, one, {}, {})

    def test_strict_waiver_requires_code_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "waiver.txt"
            path.write_text("router source-review-only\n")
            with self.assertRaisesRegex(ValueError, "invalid kernel waiver"):
                PARITY.read_waivers(str(path))
            evidence = PARITY._REPOSITORY / "tests" / "_waiver_evidence_tmp.txt"
            evidence.write_text("line 1\nline 2\n")
            try:
                path.write_text(
                    f"KERNEL router {evidence.relative_to(PARITY._REPOSITORY)}:2 "
                    "reviewed route replacement\n"
                )
                self.assertEqual(PARITY.read_waivers(str(path)), {"router"})
            finally:
                evidence.unlink(missing_ok=True)

    def test_global_inventory_overflow_fails_compare(self):
        row = {"a": [1, 1e308], "b": [1, 1e308]}
        with self.assertRaisesRegex(ValueError, "overflows"):
            PARITY.compare(row, row, min_ms=2.0, min_call_ratio=0.95)

    def test_equal_inventory_passes(self):
        row = {"kernel": [10, 10_000.0]}
        failures, lines = PARITY.compare(
            row, row, min_ms=2.0, min_call_ratio=0.95
        )
        self.assertEqual(failures, 0)
        self.assertIn("RESULT PASS 0", lines)

    def test_cli_input_errors_are_exit_two(self):
        with tempfile.TemporaryDirectory() as directory:
            broken = Path(directory) / "broken.json.gz"
            broken.write_bytes(b"\x1f\x8b")
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools/u2_kernel_parity.py"),
                    str(broken),
                    str(broken),
                ],
                text=True,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("ERROR", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_identity_generator_creates_adjacent_bound_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "trace.json.gz"
            write_trace(trace, [("kernel", 1, 10)], steps=60)
            output = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools/u2_trace_identity.py"),
                    str(trace),
                    "--phase",
                    "C1",
                    "--execution",
                    "graph",
                    "--shapes",
                    "batch=1,width<=8",
                    "--work",
                    "60-spec-steps",
                    "--route",
                    "kernel=1",
                ],
                text=True,
                capture_output=True,
            )
            self.assertEqual(output.returncode, 0, output.stderr)
            inventory = PARITY.load(str(trace))
            self.assertEqual(PARITY.load_identity(inventory)["sha"], "aaaaaaaaaaaa")

    def test_unverified_diagnostic_never_returns_success(self):
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "trace.json.gz"
            write_trace(trace, [("kernel", 1, 10)])
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools/u2_kernel_parity.py"),
                    "--unverified",
                    str(trace),
                    str(trace),
                ],
                text=True,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 3, result.stderr)
            self.assertIn("RESULT UNVERIFIED", result.stdout)
            self.assertNotIn("RESULT PASS", result.stdout)

    def test_narrow_upstream_template_normalizations(self):
        self.assertEqual(
            PARITY.norm(
                "void sglang::act_and_mul_kernel<__nv_bfloat16, (sglang::ActivationKind)0, "
                "false, false, false, false>(sglang::ActivationParams)"
            ),
            "sglang:act_and_mul_silu_bf16",
        )
        self.assertEqual(
            PARITY.norm(
                "void sglang::act_and_mul_kernel<__nv_bfloat16, (sglang::ActivationKind)0, "
                "false, false, false, false, false>(sglang::ActivationParams)"
            ),
            "sglang:act_and_mul_silu_bf16",
        )
        self.assertEqual(
            PARITY.norm(
                "void sglang::qsa_index_q_prep_kernel<__nv_bfloat16, 128, true, true>"
                "(sglang::QsaIndexQPrepParams)"
            ),
            PARITY.norm(
                "void sglang::qsa_index_q_prep_kernel<__nv_bfloat16, __nv_bfloat16, 128, "
                "true, true>(sglang::QsaIndexQPrepParams)"
            ),
        )
        self.assertEqual(
            PARITY.norm(
                "void at::native::vectorized_elementwise_kernel<4, Op, std::array<char*, 2ul>>()"
            ),
            PARITY.norm(
                "void at::native::vectorized_elementwise_kernel<4, Op, std::array<char*, 2ul>, false>()"
            ),
        )

    def test_trace_inventory_excludes_kernel_tail_after_last_step_marker(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tail.json.gz"
            events = []
            events.append(
                {
                    "ph": "X",
                    "cat": "kernel",
                    "name": "before-first-step",
                    "dur": 1,
                    "ts": 0,
                }
            )
            marker_starts = []
            for index in range(60):
                start = index * 10 + 2 + (100 if index >= 30 else 0)
                marker_starts.append(start)
                events.append(
                    {
                        "ph": "X",
                        "cat": "kernel",
                        "name": "_qsa_draft_graph_metadata_kernel",
                        "dur": 1,
                        "ts": start,
                    }
                )
                events.append(
                    {
                        "ph": "X",
                        "cat": "kernel",
                        "name": "route",
                        "dur": 2,
                        "ts": start,
                    }
                )
            events.append(
                {
                    "ph": "X",
                    "cat": "kernel",
                    "name": "profile-tail",
                    "dur": 10,
                    "ts": marker_starts[-1] + 20,
                }
            )
            write_trace(path, [], trace_events=events)
            inventory = PARITY.load(str(path))
            self.assertEqual(inventory.metadata["steps"], 60)
            self.assertEqual(inventory["route"][0], 60)
            self.assertNotIn("before-first-step", inventory)
            self.assertNotIn("profile-tail", inventory)

    def test_replace_rule_accepts_faster_and_rejects_slower_with_engine_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            engine = root / "engine"
            engine.mkdir()
            src = engine / "kv.py"
            src.write_text("line1\nline2\n")
            waiver = root / "waivers.txt"
            waiver.write_text(
                "REPLACE old_k -> new_k kv.py:2 fused kv store replacement\n"
            )
            repls = PARITY.read_replacements(str(waiver), engine_root=engine)
            self.assertEqual(repls, {"old_k": "new_k"})
            self.assertEqual(PARITY.read_waivers(str(waiver), engine_root=engine), set())

            ref = {"old_k": [100, 9_000.0]}
            cand_fast = {"new_k": [50, 1_000.0]}
            failures, lines = PARITY.compare(
                ref, cand_fast, min_ms=2.0, min_call_ratio=0.95, replacements=repls
            )
            self.assertEqual(failures, 0)
            self.assertTrue(any("REPLACED" in line for line in lines))

            cand_slow = {"new_k": [50, 12_000.0]}
            failures, lines = PARITY.compare(
                ref, cand_slow, min_ms=2.0, min_call_ratio=0.95, replacements=repls
            )
            self.assertEqual(failures, 1)
            self.assertTrue(any("REPL_SLOW" in line for line in lines))

    def test_replace_rule_supports_many_to_many_and_rejects_partial_groups(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            engine = root / "engine"
            engine.mkdir()
            (engine / "fuse.py").write_text("line1\nline2\n")
            waiver = root / "groups.txt"
            waiver.write_text(
                "REPLACE old_a@@old_b -> new_a@@new_b fuse.py:2 fused group\n"
            )
            repls = PARITY.read_replacements(str(waiver), engine_root=engine)
            ref = {"old_a": [60, 2_000.0], "old_b": [60, 3_000.0]}
            cand = {"new_a": [60, 2_500.0], "new_b": [60, 2_500.0]}
            failures, lines = PARITY.compare(
                ref, cand, min_ms=2.0, min_call_ratio=0.95, replacements=repls
            )
            self.assertEqual(failures, 0)
            self.assertTrue(any("REPLACED" in line for line in lines))

            cand.pop("new_b")
            failures, lines = PARITY.compare(
                ref, cand, min_ms=2.0, min_call_ratio=0.95, replacements=repls
            )
            self.assertEqual(failures, 3)
            self.assertTrue(any("MISSING" in line for line in lines))
            self.assertTrue(any("NEW" in line for line in lines))

            overlap = root / "overlap.txt"
            overlap.write_text(
                "REPLACE old_a -> new_a fuse.py:2 one\n"
                "REPLACE old_b -> new_a fuse.py:2 two\n"
            )
            with self.assertRaisesRegex(ValueError, "reuses kernel"):
                PARITY.read_replacements(str(overlap), engine_root=engine)

            overlap.write_text("REPLACE shared -> shared fuse.py:2 self-overlap\n")
            with self.assertRaisesRegex(ValueError, "reuses kernel"):
                PARITY.read_replacements(str(overlap), engine_root=engine)

            spaced = root / "spaced.txt"
            spaced.write_text(
                "REPLACE at::native::old<T, 1> -> at::native::new<T, 1> "
                "fuse.py:2 generated C++ name\n"
            )
            self.assertEqual(
                PARITY.read_replacements(str(spaced), engine_root=engine),
                {"at::native::old<T, 1>": "at::native::new<T, 1>"},
            )


if __name__ == "__main__":
    unittest.main()
