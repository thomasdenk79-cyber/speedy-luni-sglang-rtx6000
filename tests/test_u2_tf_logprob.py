import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "u2_tf_logprob.py"


def _write_jsonl(path: Path, rows: list[dict]) -> Path:
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def _make_valid_corpus(n_prompts=12, pos_per_prompt=38, delta=0.0, flip_first=False):
    rows = []
    for pid in range(n_prompts):
        positions = []
        for idx in range(pos_per_prompt):
            tok = 100 + idx
            top1 = tok + 1 if (flip_first and pid == 0 and idx == 0) else tok
            positions.append({"ref": tok, "top1": top1, "logprob": -0.5 - delta})
        rows.append({"id": pid, "positions": positions})
    return rows


class U2TfLogprobTests(unittest.TestCase):
    def _run(self, *args):
        return subprocess.run(
            [sys.executable, str(TOOL), *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_rejects_empty_truncated_duplicate_none_and_nonfinite(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            out = d / "out.json"

            # Empty file
            empty = d / "empty.jsonl"
            empty.write_text("", encoding="utf-8")
            res = self._run("compare", "--base", str(empty), "--candidate", str(empty), "--output", str(out))
            self.assertEqual(res.returncode, 2)
            self.assertIn("empty", res.stderr)

            # Truncated prompt coverage (< 12 prompts / < 447 positions)
            short = _write_jsonl(d / "short.jsonl", _make_valid_corpus(n_prompts=2, pos_per_prompt=10))
            res = self._run("compare", "--base", str(short), "--candidate", str(short), "--output", str(out))
            self.assertEqual(res.returncode, 2)
            self.assertIn("insufficient prompt coverage", res.stderr)

            # Duplicate prompt ID
            dup_rows = _make_valid_corpus(n_prompts=12, pos_per_prompt=38)
            dup_rows.append(dup_rows[0])
            dup = _write_jsonl(d / "dup.jsonl", dup_rows)
            res = self._run("compare", "--base", str(dup), "--candidate", str(dup), "--output", str(out))
            self.assertEqual(res.returncode, 2)
            self.assertIn("duplicate id", res.stderr)

            # top1=None
            bad_top = _make_valid_corpus()
            bad_top[0]["positions"][0]["top1"] = None
            bad_top_p = _write_jsonl(d / "bad_top.jsonl", bad_top)
            res = self._run("compare", "--base", str(bad_top_p), "--candidate", str(bad_top_p), "--output", str(out))
            self.assertEqual(res.returncode, 2)
            self.assertIn("top1", res.stderr)

            # NaN logprob
            bad_lp = _make_valid_corpus()
            bad_lp[0]["positions"][0]["logprob"] = float("nan")
            bad_lp_p = _write_jsonl(d / "bad_lp.jsonl", bad_lp)
            res = self._run("compare", "--base", str(bad_lp_p), "--candidate", str(bad_lp_p), "--output", str(out))
            self.assertEqual(res.returncode, 2)
            self.assertIn("nonfinite", res.stderr)

            # Position count mismatch
            base = _write_jsonl(d / "base.jsonl", _make_valid_corpus())
            trunc = _make_valid_corpus()
            trunc[0]["positions"] = trunc[0]["positions"][:-1]
            trunc_p = _write_jsonl(d / "trunc.jsonl", trunc)
            res = self._run("compare", "--base", str(base), "--candidate", str(trunc_p), "--output", str(out))
            self.assertEqual(res.returncode, 2)
            self.assertIn("position count mismatch", res.stderr)

    def test_exact_repeat_and_thresholds(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            out = d / "out.json"
            base = _write_jsonl(d / "base.jsonl", _make_valid_corpus())
            same = _write_jsonl(d / "same.jsonl", _make_valid_corpus())
            drifted = _write_jsonl(d / "drifted.jsonl", _make_valid_corpus(delta=0.2, flip_first=True))

            res = self._run(
                "compare", "--base", str(base), "--candidate", str(same),
                "--output", str(out), "--exact-repeat",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(out.read_text())
            self.assertEqual(payload["verdict"], "PASS")
            self.assertEqual(payload["abs_dlogprob_max"], 0.0)

            res_fail = self._run(
                "compare", "--base", str(base), "--candidate", str(drifted),
                "--output", str(out), "--exact-repeat",
            )
            self.assertEqual(res_fail.returncode, 1)
            payload = json.loads(out.read_text())
            self.assertEqual(payload["verdict"], "FAIL")
            self.assertEqual(len(payload["violations"]), 2)

            res_thresh = self._run(
                "compare", "--base", str(base), "--candidate", str(drifted),
                "--output", str(out),
                "--min-top1-rate", "0.95", "--max-mean-abs", "0.25", "--max-abs", "0.25",
            )
            self.assertEqual(res_thresh.returncode, 0, res_thresh.stderr)

            res_thresh_fail = self._run(
                "compare", "--base", str(base), "--candidate", str(drifted),
                "--output", str(out), "--max-mean-abs", "0.10",
            )
            self.assertEqual(res_thresh_fail.returncode, 1)

    def test_real_a4_self_repeat_passes_exact_repeat(self):
        a4 = ROOT / "docs/u2/evidence/g2/a4/tf-logprob.jsonl"
        if not a4.exists():
            self.skipTest("a4 tf-logprob evidence not present")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.json"
            res = self._run(
                "compare", "--base", str(a4), "--candidate", str(a4),
                "--output", str(out), "--exact-repeat",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(out.read_text())
            self.assertEqual(payload["prompts"], 12)
            self.assertEqual(payload["positions"], 447)
            self.assertEqual(payload["verdict"], "PASS")


if __name__ == "__main__":
    unittest.main()
