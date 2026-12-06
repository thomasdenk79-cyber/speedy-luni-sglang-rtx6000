import json
import tempfile
import unittest
from pathlib import Path

from tools.u2_g2_exact import PROMPTS, compare


class G2ExactTests(unittest.TestCase):
    @staticmethod
    def write_corpus(path: Path, token_ids=True) -> None:
        rows = []
        for index, prompt in enumerate(PROMPTS, 1):
            rows.append(
                {
                    "id": index,
                    "prompt": prompt,
                    "text": f"answer-{index}",
                    "finish_reason": "stop",
                    "prompt_ids": [index] if token_ids else None,
                    "completion_ids": [100 + index] if token_ids else None,
                    "usage": {},
                }
            )
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))

    def test_equal_text_and_token_ids_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_corpus(root / "a.jsonl")
            self.write_corpus(root / "b.jsonl")
            self.assertEqual(
                compare(root / "a.jsonl", root / "b.jsonl", root / "out.json"), 0
            )

    def test_empty_token_ids_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_corpus(root / "a.jsonl")
            self.write_corpus(root / "b.jsonl")
            rows = [json.loads(line) for line in (root / "b.jsonl").read_text().splitlines()]
            rows[0]["completion_ids"] = []
            (root / "b.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
            with self.assertRaisesRegex(SystemExit, "token IDs are unavailable"):
                compare(root / "a.jsonl", root / "b.jsonl", root / "out.json")

    def test_boolean_token_ids_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_corpus(root / "a.jsonl")
            self.write_corpus(root / "b.jsonl")
            rows = [json.loads(line) for line in (root / "b.jsonl").read_text().splitlines()]
            rows[0]["prompt_ids"] = [True]
            (root / "b.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
            with self.assertRaisesRegex(SystemExit, "token IDs are unavailable"):
                compare(root / "a.jsonl", root / "b.jsonl", root / "out.json")

    def test_reordered_corpus_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_corpus(root / "a.jsonl")
            self.write_corpus(root / "b.jsonl")
            rows = [json.loads(line) for line in (root / "b.jsonl").read_text().splitlines()]
            (root / "b.jsonl").write_text(
                "".join(json.dumps(row) + "\n" for row in [rows[1], rows[0], *rows[2:]])
            )
            with self.assertRaisesRegex(SystemExit, "candidate corpus order/identity"):
                compare(root / "a.jsonl", root / "b.jsonl", root / "out.json")

    def test_missing_token_ids_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_corpus(root / "a.jsonl")
            self.write_corpus(root / "b.jsonl", token_ids=False)
            with self.assertRaisesRegex(SystemExit, "token IDs are unavailable"):
                compare(root / "a.jsonl", root / "b.jsonl", root / "out.json")


if __name__ == "__main__":
    unittest.main()
