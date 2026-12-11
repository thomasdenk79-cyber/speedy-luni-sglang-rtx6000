import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
MODULE_PATH = ROOT / "tools/hb-donor-warmup.py"
SPEC = importlib.util.spec_from_file_location("hb_donor_warmup", MODULE_PATH)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class HbDonorWarmupTests(unittest.TestCase):
    def run_main(self, completions, model="flash-next", expect_model="flash-next"):
        output = Path(self.tmp.name) / "warmup.json"

        def request_json(url, body, timeout):
            del timeout
            if body is None:
                return {"data": [{"id": model}]}, 0.01
            return completions.pop(0), 0.02

        with mock.patch.object(MODULE, "request_json", side_effect=request_json):
            with mock.patch.object(
                sys,
                "argv",
                [
                    str(MODULE_PATH),
                    "--output",
                    str(output),
                    "--expect-model",
                    expect_model,
                    "--timeout",
                    "5",
                ],
            ):
                result = MODULE.main()
        return result, json.loads(output.read_text())

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    @staticmethod
    def good(text="decoded"):
        return {
            "choices": [{"text": text}],
            "usage": {"prompt_tokens": 8, "completion_tokens": 8},
        }

    def test_c1_and_concurrent_c4_require_positive_decode(self):
        result, evidence = self.run_main([self.good() for _ in range(5)])
        self.assertEqual(result, 0)
        self.assertEqual(evidence["model"], "flash-next")
        self.assertEqual(len(evidence["c4"]), 4)
        self.assertTrue(all(row["completion_tokens"] == 8 for row in evidence["c4"]))

    def test_empty_text_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "empty text"):
            self.run_main([self.good("")])

    def test_wrong_model_is_rejected_before_decode(self):
        with self.assertRaisesRegex(RuntimeError, "!= expected"):
            self.run_main([], model="tiny-stub")

    def test_invalid_token_counts_are_rejected(self):
        invalid = self.good()
        invalid["usage"]["completion_tokens"] = 9
        with self.assertRaisesRegex(RuntimeError, "invalid output tokens"):
            self.run_main([invalid] + [self.good() for _ in range(4)])

        invalid = self.good()
        invalid["usage"]["prompt_tokens"] = 0
        with self.assertRaisesRegex(RuntimeError, "invalid prompt tokens"):
            self.run_main([invalid] + [self.good() for _ in range(4)])


if __name__ == "__main__":
    unittest.main()
