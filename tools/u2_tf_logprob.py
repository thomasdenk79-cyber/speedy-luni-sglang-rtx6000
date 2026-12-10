#!/usr/bin/env python3
"""Teacher-forced logprob exactness for U2 A/B arms (fail-closed gate).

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
import sys
import urllib.request
from pathlib import Path


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_finite_number(value) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(float(value))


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
    if len(rows) != len(completion_ids) or len(tops) != len(completion_ids):
        raise ValueError(
            f"scored length mismatch: expected {len(completion_ids)}, "
            f"got rows={len(rows)} tops={len(tops)}"
        )
    scored = []
    for index, ((lp, tok, _), top) in enumerate(zip(rows, tops)):
        top1 = top[0][1] if top else None
        if not _is_int(tok) or not _is_int(top1) or not _is_finite_number(lp):
            raise ValueError(
                f"invalid engine score at pos={index}: ref={tok!r} top1={top1!r} lp={lp!r}"
            )
        scored.append({"ref": tok, "logprob": float(lp), "top1": top1})
    return scored


def load_reference(path: str) -> list[dict]:
    lines = [line for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    if not lines:
        raise ValueError(f"reference file {path} is empty")
    rows = []
    seen = set()
    for lineno, line in enumerate(lines, 1):
        row = json.loads(line)
        if not isinstance(row, dict):
            raise ValueError(f"reference {path}:{lineno} is not a JSON object")
        pid = row.get("id")
        if pid is None or isinstance(pid, bool) or not isinstance(pid, (str, int)):
            raise ValueError(f"reference {path}:{lineno} has invalid id")
        if pid in seen:
            raise ValueError(f"reference {path}:{lineno} has duplicate id {pid!r}")
        seen.add(pid)
        prompt_ids = row.get("prompt_ids")
        completion_ids = row.get("completion_ids")
        if (
            not isinstance(prompt_ids, list)
            or not prompt_ids
            or not isinstance(completion_ids, list)
            or not completion_ids
        ):
            raise ValueError(
                f"reference {path}:{lineno} (id={pid!r}) lacks non-empty "
                "prompt_ids/completion_ids (did you pass a scored tf-logprob.jsonl?)"
            )
        rows.append(row)
    return rows


def load_scored(path: str) -> dict:
    raw_text = Path(path).read_text(encoding="utf-8")
    lines = [line for line in raw_text.splitlines() if line.strip()]
    if not lines:
        raise ValueError(f"scored TF file {path} is empty")
    loaded = {}
    for lineno, line in enumerate(lines, 1):
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"scored TF file {path}:{lineno} invalid JSON: {exc}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"scored TF file {path}:{lineno} is not a JSON object")
        pid = row.get("id")
        if pid is None or isinstance(pid, bool) or not isinstance(pid, (str, int)):
            raise ValueError(f"scored TF file {path}:{lineno} has invalid id {pid!r}")
        if pid in loaded:
            raise ValueError(f"scored TF file {path}:{lineno} has duplicate id {pid!r}")
        positions = row.get("positions")
        if not isinstance(positions, list) or not positions:
            raise ValueError(
                f"scored TF file {path}:{lineno} (id={pid!r}) has empty or invalid positions"
            )
        for pos_idx, entry in enumerate(positions):
            if not isinstance(entry, dict):
                raise ValueError(
                    f"scored TF file {path}:{lineno} id={pid!r} pos={pos_idx} is not an object"
                )
            ref = entry.get("ref")
            top1 = entry.get("top1")
            lp = entry.get("logprob")
            if not _is_int(ref):
                raise ValueError(
                    f"scored TF file {path}:{lineno} id={pid!r} pos={pos_idx} invalid ref {ref!r}"
                )
            if not _is_int(top1):
                raise ValueError(
                    f"scored TF file {path}:{lineno} id={pid!r} pos={pos_idx} missing/invalid top1 {top1!r}"
                )
            if not _is_finite_number(lp):
                raise ValueError(
                    f"scored TF file {path}:{lineno} id={pid!r} pos={pos_idx} missing/nonfinite logprob {lp!r}"
                )
        loaded[pid] = row
    return loaded


def run(args) -> int:
    reference = load_reference(args.reference)
    out = []
    for row in reference:
        out.append(
            {
                "id": row["id"],
                "positions": score(args.url, row["prompt_ids"], row["completion_ids"]),
            }
        )
    Path(args.output).write_text(
        "".join(json.dumps(r) + "\n" for r in out), encoding="utf-8"
    )
    return 0


def compare_scored(
    base: dict,
    cand: dict,
    *,
    min_prompts: int = 12,
    min_positions: int = 447,
    exact_repeat: bool = False,
    min_top1_rate: float | None = None,
    max_mean_abs: float | None = None,
    max_p99_abs: float | None = None,
    max_abs: float | None = None,
) -> tuple[dict, list[str]]:
    if base.keys() != cand.keys():
        raise ValueError(
            f"prompt set mismatch: base={sorted(base)!r} cand={sorted(cand)!r}"
        )
    if len(base) < min_prompts:
        raise ValueError(
            f"insufficient prompt coverage: got {len(base)}, required >= {min_prompts}"
        )
    agree = 0
    total = 0
    deltas: list[float] = []
    for key in sorted(base):
        a, b = base[key]["positions"], cand[key]["positions"]
        if len(a) != len(b):
            raise ValueError(
                f"position count mismatch for prompt {key!r}: base={len(a)} cand={len(b)}"
            )
        if [p["ref"] for p in a] != [p["ref"] for p in b]:
            raise ValueError(f"reference tokens differ for prompt {key!r}")
        for x, y in zip(a, b):
            total += 1
            if x["top1"] == y["top1"]:
                agree += 1
            deltas.append(abs(float(x["logprob"]) - float(y["logprob"])))

    if total < min_positions:
        raise ValueError(
            f"insufficient position coverage: got {total}, required >= {min_positions}"
        )

    top1_rate = agree / total
    mean_abs = statistics.fmean(deltas)
    p99_abs = sorted(deltas)[int(0.99 * (len(deltas) - 1))]
    peak_abs = max(deltas)

    violations: list[str] = []
    if exact_repeat:
        if agree != total:
            violations.append(f"exact_repeat top1_matches={agree}/{total} != 100%")
        if peak_abs != 0.0:
            violations.append(f"exact_repeat abs_dlogprob_max={peak_abs} != 0.0")
    if min_top1_rate is not None and top1_rate < min_top1_rate:
        violations.append(f"top1_agreement={top1_rate:.6f} < {min_top1_rate}")
    if max_mean_abs is not None and mean_abs > max_mean_abs:
        violations.append(f"abs_dlogprob_mean={mean_abs:.6f} > {max_mean_abs}")
    if max_p99_abs is not None and p99_abs > max_p99_abs:
        violations.append(f"abs_dlogprob_p99={p99_abs:.6f} > {max_p99_abs}")
    if max_abs is not None and peak_abs > max_abs:
        violations.append(f"abs_dlogprob_max={peak_abs:.6f} > {max_abs}")

    result = {
        "prompts": len(base),
        "positions": total,
        "top1_matches": agree,
        "top1_agreement": top1_rate,
        "abs_dlogprob_mean": mean_abs,
        "abs_dlogprob_p99": p99_abs,
        "abs_dlogprob_max": peak_abs,
        "verdict": "FAIL" if violations else "PASS",
        "violations": violations,
    }
    return result, violations


def compare(args) -> int:
    base = load_scored(args.base)
    cand = load_scored(args.candidate)
    result, violations = compare_scored(
        base,
        cand,
        min_prompts=args.min_prompts,
        min_positions=args.min_positions,
        exact_repeat=args.exact_repeat,
        min_top1_rate=args.min_top1_rate,
        max_mean_abs=args.max_mean_abs,
        max_p99_abs=args.max_p99_abs,
        max_abs=args.max_abs,
    )
    Path(args.output).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result))
    return 1 if violations else 0


def main() -> int:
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
    c.add_argument("--min-prompts", type=int, default=12)
    c.add_argument("--min-positions", type=int, default=447)
    c.add_argument("--exact-repeat", action="store_true")
    c.add_argument("--min-top1-rate", type=float, default=None)
    c.add_argument("--max-mean-abs", type=float, default=None)
    c.add_argument("--max-p99-abs", type=float, default=None)
    c.add_argument("--max-abs", type=float, default=None)
    args = parser.parse_args()
    try:
        return run(args) if args.cmd == "run" else compare(args)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
