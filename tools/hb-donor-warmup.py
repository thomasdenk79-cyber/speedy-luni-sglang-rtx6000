#!/usr/bin/env python3
"""Fail-closed warm decode at C1 and C4 for the controlled donor launch."""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import time
import urllib.request
from pathlib import Path

MAX_TOKENS = 8


def request_json(url: str, body: dict | None, timeout: int) -> tuple[dict, float]:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"} if data is not None else {},
        method="GET" if data is None else "POST",
    )
    started = time.monotonic()
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read()), time.monotonic() - started


def completion(base_url: str, model: str, prompt: str, timeout: int) -> dict:
    payload, seconds = request_json(
        base_url.rstrip("/") + "/v1/completions",
        {"model": model, "prompt": prompt, "max_tokens": MAX_TOKENS, "temperature": 0},
        timeout,
    )
    choices = payload.get("choices") or []
    if not choices or not isinstance(choices[0].get("text"), str):
        raise RuntimeError(f"completion has no text: {payload}")
    text = choices[0]["text"]
    if not text.strip():
        raise RuntimeError(f"completion returned empty text: {payload}")
    return {
        "latency_s": round(seconds, 6),
        "prompt_tokens": (payload.get("usage") or {}).get("prompt_tokens"),
        "completion_tokens": (payload.get("usage") or {}).get("completion_tokens"),
        "text": text[:120],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:30000")
    parser.add_argument("--output", required=True)
    parser.add_argument("--expect-model", default="flash-next")
    parser.add_argument("--timeout", type=int, default=900)
    args = parser.parse_args()

    models, _ = request_json(args.url.rstrip("/") + "/v1/models", None, args.timeout)
    model_ids = [item.get("id") for item in (models.get("data") or []) if item.get("id")]
    if len(model_ids) != 1:
        raise RuntimeError(f"expected exactly one served model, got {model_ids}")
    model = model_ids[0]
    if model != args.expect_model:
        raise RuntimeError(f"served model {model!r} != expected {args.expect_model!r}")

    c1 = completion(args.url, model, "Reply with donor warmup C1.", args.timeout)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures = [
            pool.submit(
                completion,
                args.url,
                model,
                f"Reply with donor warmup C4 request {index}.",
                args.timeout,
            )
            for index in range(4)
        ]
        c4 = [future.result() for future in futures]

    for row in [c1, *c4]:
        prompt_tokens = row["prompt_tokens"]
        completion_tokens = row["completion_tokens"]
        if not isinstance(prompt_tokens, int) or prompt_tokens <= 0:
            raise RuntimeError(f"completion reported invalid prompt tokens: {row}")
        if (
            not isinstance(completion_tokens, int)
            or completion_tokens <= 0
            or completion_tokens > MAX_TOKENS
        ):
            raise RuntimeError(f"completion reported invalid output tokens: {row}")
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"model": model, "c1": c1, "c4": c4}, indent=2) + "\n")
    print(json.dumps({"model": model, "c1": 1, "c4": len(c4), "output": str(output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
