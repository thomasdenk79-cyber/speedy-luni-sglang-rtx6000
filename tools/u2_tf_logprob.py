#!/usr/bin/env python3
"""Teacher-forced logprob exactness for U2 A/B arms.

Free-running greedy text is not a usable exactness gate here: the control
itself diverges between identical sequential requests (speculative verify
width, radix-cache hits and batch shape change the kernel numerics). This
tool scores one fixed token sequence per prompt in a single prefill, so every
arm sees identical inputs and only the numerics differ.

  run      score the pinned reference sequences on a live engine
  compare  per-position top-1 agreement and |delta logprob| between two runs

The reference sequences are the prompt and completion token IDs of the
committed A1 greedy corpus (docs/u2/evidence/g2/a1/exact.jsonl).
"""
import argparse
import json
import math
import statistics
import urllib.request
from pathlib import Path


def score(url, prompt_ids, completion_ids):
    body = {
        "input_ids": prompt_ids + completion_ids,
        "sampling_params": {"max_new_tokens": 1, "temperature": 0},
        "return_logprob": True,
        "logprob_start_len": len(prompt_ids) - 1,
        "top_logprobs_num": 1,
    }
    request = urllib.request.Request(
        url.rstrip("/") + "/generate",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=600) as response:
        meta = json.loads(response.read())["meta_info"]
    # input_token_logprobs[i] scores token i+start given the prefix before it.
    rows = meta["input_token_logprobs"][1:]
    tops = meta["input_top_logprobs"][1:]
    return [
        {"ref": tok, "logprob": lp, "top1": top[0][1] if top else None}
        for (lp, tok, _), top in zip(rows, tops)
    ]


def run(args):
    reference = [json.loads(line) for line in Path(args.reference).read_text().splitlines() if line]
    out = []
    for row in reference:
        prompt_ids, completion_ids = row["prompt_ids"], row["completion_ids"]
        if not prompt_ids or not completion_ids:
            raise SystemExit(f"reference row {row['id']} lacks token IDs")
        out.append({"id": row["id"], "positions": score(args.url, prompt_ids, completion_ids)})
    Path(args.output).write_text("".join(json.dumps(r) + "\n" for r in out))


def compare(args):
    load = lambda p: {r["id"]: r for r in map(json.loads, Path(p).read_text().splitlines()) if r}
    base, cand = load(args.base), load(args.candidate)
    if base.keys() != cand.keys():
        raise SystemExit("prompt set mismatch")
    agree = total = 0
    deltas = []
    for key in sorted(base):
        a, b = base[key]["positions"], cand[key]["positions"]
        if [p["ref"] for p in a] != [p["ref"] for p in b]:
            raise SystemExit(f"reference tokens differ for prompt {key}")
        for x, y in zip(a, b):
            total += 1
            agree += x["top1"] == y["top1"]
            if x["logprob"] is not None and y["logprob"] is not None:
                deltas.append(abs(x["logprob"] - y["logprob"]))
    result = {
        "positions": total,
        "top1_agreement": agree / total if total else math.nan,
        "abs_dlogprob_mean": statistics.fmean(deltas) if deltas else math.nan,
        "abs_dlogprob_p99": sorted(deltas)[int(0.99 * (len(deltas) - 1))] if deltas else math.nan,
        "abs_dlogprob_max": max(deltas) if deltas else math.nan,
    }
    Path(args.output).write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--url", default="http://127.0.0.1:30000")
    r.add_argument("--reference", default="docs/u2/evidence/g2/a1/exact.jsonl")
    r.add_argument("--output", required=True)
    c = sub.add_parser("compare")
    c.add_argument("--base", required=True)
    c.add_argument("--candidate", required=True)
    c.add_argument("--output", required=True)
    args = parser.parse_args()
    run(args) if args.cmd == "run" else compare(args)


if __name__ == "__main__":
    main()
