#!/usr/bin/env python3
"""G1 smoke: 20 completed requests, including long-prefill and radix reuse."""
import argparse
import json
import time
import urllib.request
from pathlib import Path


def post(url: str, body: dict, timeout: int) -> tuple[dict, float]:
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    start = time.monotonic()
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read())
        return payload, time.monotonic() - start


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:30000")
    parser.add_argument("--model", default="qwen3.8-flash-next")
    parser.add_argument("--output", required=True)
    parser.add_argument("--timeout", type=int, default=600)
    args = parser.parse_args()

    shared = "U2 radix reuse prefix: " + "alpha beta gamma delta " * 1600
    long_prompt = shared + "\nSummarize the repeated sequence in one sentence."
    prompts = []
    prompts.extend(
        [
            {"prompt": "Say ready exactly.", "max_tokens": 2, "kind": "ready"},
            {"prompt": long_prompt, "max_tokens": 8, "kind": "long_prefill"},
            {"prompt": shared + "\nCount the words in the last sentence as one.", "max_tokens": 8, "kind": "slot_reuse"},
            {"prompt": "Explain 2+2 in one short sentence.", "max_tokens": 8, "kind": "verify"},
        ]
    )
    for index in range(4, 20):
        prompts.append(
            {
                "prompt": f"Return exactly the number {index} and no other text.",
                "max_tokens": 4,
                "kind": "repeated_decode",
            }
        )

    rows = []
    for index, case in enumerate(prompts, 1):
        payload, seconds = post(
            args.url.rstrip("/") + "/v1/completions",
            {
                "model": args.model,
                "prompt": case["prompt"],
                "max_tokens": case["max_tokens"],
                "temperature": 0,
            },
            args.timeout,
        )
        choices = payload.get("choices") or []
        if not choices or "text" not in choices[0]:
            raise RuntimeError(f"request {index} returned no completion: {payload}")
        rows.append(
            {
                "request": index,
                "kind": case["kind"],
                "latency_s": round(seconds, 6),
                "text": choices[0]["text"][:120],
                "prompt_tokens": payload.get("usage", {}).get("prompt_tokens"),
                "completion_tokens": payload.get("usage", {}).get("completion_tokens"),
            }
        )

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows))
    print(json.dumps({"requests": len(rows), "kinds": sorted({r["kind"] for r in rows}), "output": str(output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
