#!/usr/bin/env python3
"""Create a trace-hash-bound C1 identity manifest from capture evidence."""

import argparse
import json
import re
from pathlib import Path

from u2_kernel_parity import _DURATION, load


def route_spec(value: str) -> tuple[str, int]:
    if "=" not in value:
        raise argparse.ArgumentTypeError("route must be normalized-name=call-count")
    name, count_text = value.rsplit("=", 1)
    try:
        count = int(count_text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("route count must be an integer") from exc
    if not name or count <= 0:
        raise argparse.ArgumentTypeError("route needs a name and positive count")
    return name, count


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("trace")
    parser.add_argument("--phase", required=True)
    parser.add_argument("--execution", required=True)
    parser.add_argument("--shapes", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--route", action="append", type=route_spec, required=True)
    parser.add_argument("--sha", default="")
    parser.add_argument("--output", default="")
    args = parser.parse_args()

    inventory = load(args.trace)
    match = _DURATION.search(str(inventory.metadata["trace_name"] or ""))
    if match is None:
        parser.error("traceName has no parseable engine SHA")
    sha = args.sha or match.group(1)
    if not re.fullmatch(r"[0-9a-f]{7,40}", sha):
        parser.error("--sha must be 7-40 lowercase hexadecimal characters")
    if args.phase != "C1":
        parser.error("P16 currently accepts only C1 traces")
    if inventory.metadata["steps"] != 60:
        parser.error(
            f"trace has {inventory.metadata['steps']} spec-step marker kernels, expected 60"
        )
    routes = dict(args.route)
    for name, expected in routes.items():
        observed = inventory.get(name, [0])[0]
        if observed != expected:
            parser.error(f"route {name!r} expected {expected}, observed {observed}")
    payload = {
        "trace_sha256": inventory.metadata["trace_sha256"],
        "sha": sha,
        "phase": args.phase,
        "steps": inventory.metadata["steps"],
        "execution": args.execution,
        "shapes": args.shapes,
        "work": args.work,
        "routes": routes,
    }
    output = Path(args.output or inventory.path + ".identity.json")
    if output != Path(inventory.path + ".identity.json"):
        parser.error("identity manifest must be adjacent to its trace")
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
