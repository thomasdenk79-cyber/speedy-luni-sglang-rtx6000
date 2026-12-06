import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import u2_smoke


class SmokeTests(unittest.TestCase):
    def test_twenty_request_plan_has_required_kinds_and_jsonl(self):
        response = {"choices": [{"text": "ok"}], "usage": {"prompt_tokens": 1, "completion_tokens": 1}}
        calls = []

        def fake_post(url, body, timeout):
            calls.append((url, body, timeout))
            return response, 0.125

        with tempfile.TemporaryDirectory() as folder, patch.object(u2_smoke, "post", fake_post), patch(
            "sys.argv", ["u2_smoke.py", "--output", str(Path(folder) / "smoke.jsonl"), "--timeout", "9"]
        ):
            self.assertEqual(u2_smoke.main(), 0)
            rows = [line for line in (Path(folder) / "smoke.jsonl").read_text().splitlines() if line]
        self.assertEqual(len(calls), 20)
        self.assertEqual(len(rows), 20)
        self.assertEqual(
            {row["kind"] for row in map(json.loads, rows)},
            {"ready", "long_prefill", "slot_reuse", "verify", "repeated_decode"},
        )
        bodies = [body for _, body, _ in calls]
        self.assertTrue(max(len(body["prompt"]) for body in bodies) > 20_000)
        self.assertTrue(any(body["prompt"].startswith(bodies[1]["prompt"][:100]) for body in bodies[2:]))


if __name__ == "__main__":
    unittest.main()
