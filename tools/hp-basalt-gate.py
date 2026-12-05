#!/usr/bin/env python3
"""Fail closed before sending work to the HP Basalt Qwen4 endpoint."""

from __future__ import annotations

import argparse
import json
import sys
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


def get_json(url: str, timeout: float) -> dict:
    try:
        with urlopen(url, timeout=timeout) as response:
            return json.load(response)
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise SystemExit(f"HP Basalt gate: cannot read {url}: {exc}") from exc


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://hp.local:8080")
    parser.add_argument("--timeout", type=float, default=10.0)
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    health = get_json(f"{base}/health", args.timeout)
    metrics = get_json(f"{base}/metrics", args.timeout)
    live = metrics.get("live") or {}
    engine = metrics.get("engine") or {}
    requests = metrics.get("requests") or []
    # Basalt returns newest requests first. Client cancellations are expected during
    # agent interruption; only engine/API errors and disconnects poison the tail.
    recent_errors = int(bool(requests) and requests[0].get("finish") in {"error", "disconnect"})

    result = {
        "base_url": base,
        "model": health.get("model"),
        "loaded": health.get("loaded"),
        "loading": health.get("loading"),
        "state": live.get("state"),
        "queued": live.get("queued"),
        "max_running": engine.get("max_running", engine.get("batch_slots")),
        "slots": engine.get("batch_slots"),
        "recent_errors": recent_errors,
    }

    failures = []
    if not health.get("loaded"):
        failures.append("model not loaded")
    if health.get("loading"):
        failures.append("model loading")
    if live.get("queued", 0) != 0:
        failures.append(f"queue depth {live.get('queued')}")
    if live.get("state") == "reading":
        failures.append("request active")
    if recent_errors:
        failures.append("latest request ended with an engine/API error")

    print(json.dumps(result, sort_keys=True))
    if failures:
        print("HP Basalt gate: HOLD — " + "; ".join(failures), file=sys.stderr)
        return 1
    print("HP Basalt gate: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
