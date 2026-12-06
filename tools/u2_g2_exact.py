#!/usr/bin/env python3
"""Run or compare the fixed greedy U2 G2 completion corpus."""
import argparse
import json
import urllib.request
from pathlib import Path

PROMPTS = [
    "Return exactly: 2+2=4",
    "Return exactly: HELLO",
    "Write one sentence: why is the sky blue?",
    "In Python, what is len('luni')? Reply with the number only.",
    "Summarize in one sentence: The quick brown fox jumps over the lazy dog.",
    "List the first five positive integers separated by commas.",
    "Translate 'hello' to German, one word only.",
    "What is the capital of France? One word only.",
    "Complete: 1, 2, 4, 8, ... with the next number only.",
    "Return the JSON {\"ok\":true} and no other text.",
    "Which number is larger, 17 or 23? Number only.",
    "Name the RGB primary colors in one short line.",
]


def run(url: str, model: str, output: Path) -> None:
    rows = []
    for index, prompt in enumerate(PROMPTS, 1):
        body = {
            "model": model,
            "prompt": prompt,
            "max_tokens": 64,
            "temperature": 0,
            "return_token_ids": True,
        }
        request = urllib.request.Request(
            url.rstrip("/") + "/v1/completions",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=600) as response:
            payload = json.loads(response.read())
        choice = payload.get("choices", [{}])[0]
        rows.append(
            {
                "id": index,
                "prompt": prompt,
                "text": choice.get("text"),
                "finish_reason": choice.get("finish_reason"),
                "prompt_ids": choice.get(
                    "prompt_token_ids",
                    payload.get("prompt_ids", payload.get("input_ids")),
                ),
                "completion_ids": choice.get(
                    "token_ids", payload.get("completion_ids", payload.get("output_ids"))
                ),
                "usage": payload.get("usage"),
            }
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows))


def compare(base: Path, candidate: Path, output: Path) -> int:
    read = lambda path: [json.loads(line) for line in path.read_text().splitlines() if line]

    def valid_ids(value: object) -> bool:
        return isinstance(value, list) and bool(value) and all(type(item) is int for item in value)
    left, right = read(base), read(candidate)
    if len(left) != len(PROMPTS) or len(right) != len(PROMPTS):
        raise SystemExit("exactness corpus length mismatch")
    expected = [(index, prompt) for index, prompt in enumerate(PROMPTS, 1)]
    if [(row.get("id"), row.get("prompt")) for row in left] != expected:
        raise SystemExit("exactness base corpus order/identity mismatch")
    if [(row.get("id"), row.get("prompt")) for row in right] != expected:
        raise SystemExit("exactness candidate corpus order/identity mismatch")
    rows = []
    for a, b in zip(left, right):
        text_equal = a["text"] == b["text"]
        ids_available = all(
            valid_ids(value)
            for value in (
                a["prompt_ids"], a["completion_ids"], b["prompt_ids"], b["completion_ids"]
            )
        )
        ids_equal = (
            a["prompt_ids"] == b["prompt_ids"]
            and a["completion_ids"] == b["completion_ids"]
            if ids_available
            else None
        )
        rows.append(
            {
                "id": a["id"],
                "prompt": a["prompt"],
                "text_equal": text_equal,
                "token_ids_available": ids_available,
                "token_ids_equal": ids_equal,
                "base_text": a["text"],
                "candidate_text": b["text"],
            }
        )
    payload = {
        "prompts": len(rows),
        "text_equal": sum(row["text_equal"] for row in rows),
        "token_ids_available": sum(row["token_ids_available"] for row in rows),
        "token_ids_equal": sum(row["token_ids_equal"] is True for row in rows),
        "rows": rows,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps(payload, sort_keys=True))
    if not all(row["token_ids_available"] for row in rows):
        raise SystemExit("exactness FAIL: prompt/completion token IDs are unavailable")
    return int(
        payload["text_equal"] != len(rows)
        or payload["token_ids_equal"] != len(rows)
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    run_parser = sub.add_parser("run")
    run_parser.add_argument("--url", default="http://127.0.0.1:30000")
    run_parser.add_argument("--model", default="qwen3.8-flash-next")
    run_parser.add_argument("--output", type=Path, required=True)
    compare_parser = sub.add_parser("compare")
    compare_parser.add_argument("--base", type=Path, required=True)
    compare_parser.add_argument("--candidate", type=Path, required=True)
    compare_parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "run":
        run(args.url, args.model, args.output)
        return 0
    return compare(args.base, args.candidate, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
