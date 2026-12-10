#!/usr/bin/env python3
"""Compare paired accuracy JSONL files and report exact per-item significance."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from acc_eval import paired_mcnemar, summarize_records, wilson


def load_jsonl(path):
    records = []
    with open(path, "r", encoding="utf-8") as stream:
        for line in stream:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def load_json(path):
    with open(path, "r", encoding="utf-8") as stream:
        return json.load(stream)


def standard_pair(base_records, candidate_records, task, thinking):
    base = summarize_records(base_records, task, thinking=thinking)
    candidate = summarize_records(candidate_records, task, thinking=thinking)
    paired = paired_mcnemar(
        base_records,
        candidate_records,
        task,
        thinking=thinking,
    )
    paired["base_correct_pct"] = base["acc_pct"]
    paired["candidate_correct_pct"] = candidate["acc_pct"]
    paired["base_ci95"] = base["ci95"]
    paired["candidate_ci95"] = candidate["ci95"]
    return paired


def validate_comparable(base_doc, candidate_doc):
    base = base_doc.get("identity", {})
    candidate = candidate_doc.get("identity", {})
    required_equal = (
        "model_served",
        "gsm8k_n",
        "mmlu_n",
        "mmlu_seed",
        "concurrency",
        "cache_state",
        "checkpoint",
        "chat_template_sha256",
        "data_sha256",
        "engine_sha",
        "long_thinking",
        "requested_depths",
        "requested_positions",
    )
    mismatches = [
        key for key in required_equal
        if base.get(key) != candidate.get(key)
    ]
    if mismatches:
        raise ValueError("runs are not comparable; mismatched identity fields: %s" % ", ".join(mismatches))
    base_modes = set(base_doc.get("scores", {}))
    candidate_modes = set(candidate_doc.get("scores", {}))
    if base_modes != candidate_modes:
        raise ValueError("runs are not comparable; thinking modes differ")
    if base.get("kv_mode") == candidate.get("kv_mode"):
        raise ValueError("runs use the same KV mode; expected distinct base and candidate modes")


def long_pair(base_records, candidate_records, depth, thinking):
    base = summarize_records(base_records, "long_context", thinking=thinking, depth=depth)
    candidate = summarize_records(candidate_records, "long_context", thinking=thinking, depth=depth)
    paired = paired_mcnemar(
        base_records,
        candidate_records,
        "long_context",
        thinking=thinking,
        depth=depth,
    )
    paired["base_correct_pct"] = base["acc_pct"]
    paired["candidate_correct_pct"] = candidate["acc_pct"]
    paired["base_ci95"] = base["ci95"]
    paired["candidate_ci95"] = candidate["ci95"]
    return paired


def main():
    parser = argparse.ArgumentParser(description="Paired KV accuracy comparison")
    parser.add_argument("--base-label", required=True)
    parser.add_argument("--candidate-label", required=True)
    parser.add_argument("--base-json", required=True)
    parser.add_argument("--candidate-json", required=True)
    parser.add_argument("--base-jsonl", required=True)
    parser.add_argument("--candidate-jsonl", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    base_doc = load_json(args.base_json)
    candidate_doc = load_json(args.candidate_json)
    base_records = load_jsonl(args.base_jsonl)
    candidate_records = load_jsonl(args.candidate_jsonl)
    validate_comparable(base_doc, candidate_doc)

    result = {
        "base": args.base_label,
        "candidate": args.candidate_label,
        "method": "same prompts, same checkpoint/template, same seed and concurrency; greedy; exact paired McNemar",
        "base_identity": base_doc.get("identity", {}),
        "candidate_identity": candidate_doc.get("identity", {}),
        "runtime_seconds": {
            "base": base_doc.get("runtime", {}),
            "candidate": candidate_doc.get("runtime", {}),
        },
        "standard": {},
        "long_context": {},
    }

    thinking_modes = sorted(set(
        mode
        for mode in (
            list(base_doc.get("scores", {}).keys())
            + list(candidate_doc.get("scores", {}).keys())
        )
    ))

    for thinking in thinking_modes:
        result["standard"][thinking] = {}
        for task in ("gsm8k", "mmlu"):
            result["standard"][thinking][task] = standard_pair(
                base_records,
                candidate_records,
                task,
                thinking,
            )

    base_depths = set()
    candidate_depths = set()
    if base_doc.get("long_context"):
        for mode, depths in base_doc["long_context"].items():
            base_depths.update(depths)
    if candidate_doc.get("long_context"):
        for mode, depths in candidate_doc["long_context"].items():
            candidate_depths.update(depths)

    for thinking in thinking_modes:
        depths = sorted(base_depths & candidate_depths)
        if depths:
            result["long_context"][thinking] = {}
        for depth in depths:
            result["long_context"][thinking][depth] = long_pair(
                base_records,
                candidate_records,
                depth,
                thinking,
            )

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)

    for thinking in thinking_modes:
        for task in ("gsm8k", "mmlu"):
            comparison = result["standard"][thinking][task]
            print(
                "%s %s %s vs %s: %+.3f pp (95%% CI %+.3f to %+.3f); exact McNemar p=%0.6f; discordance B=%d/C=%d"
                % (
                    thinking,
                    task,
                    args.candidate_label,
                    args.base_label,
                    comparison["candidate_minus_base_pp"],
                    comparison["ci95_difference_pp"]["low"],
                    comparison["ci95_difference_pp"]["high"],
                    comparison["mcnemar_exact_two_sided_p"],
                    comparison["base_correct_candidate_wrong"],
                    comparison["base_wrong_candidate_correct"],
                )
            )

    for thinking, depths in result["long_context"].items():
        for depth, comparison in depths.items():
            print(
                "%s %s %s vs %s: %+.3f pp (95%% CI %+.3f to %+.3f); exact McNemar p=%0.6f; discordance B=%d/C=%d"
                % (
                    thinking,
                    depth,
                    args.candidate_label,
                    args.base_label,
                    comparison["candidate_minus_base_pp"],
                    comparison["ci95_difference_pp"]["low"],
                    comparison["ci95_difference_pp"]["high"],
                    comparison["mcnemar_exact_two_sided_p"],
                    comparison["base_correct_candidate_wrong"],
                    comparison["base_wrong_candidate_correct"],
                )
            )

    print("comparison: %s" % out)


if __name__ == "__main__":
    main()
