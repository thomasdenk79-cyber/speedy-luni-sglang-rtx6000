#!/usr/bin/env python3
"""Statistically reproducible GSM8K, MMLU and long-context accuracy harness."""

import argparse
import csv
import datetime
from decimal import Decimal, getcontext
import hashlib
import json
import math
import os
import random
import re
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

DATA = "/srv/llm-cache/speedy/eval-data"
SEED = 20261118


def git_sha(path):
    try:
        return subprocess.run(
            ["env", "-u", "GIT_INDEX_FILE", "git", "-C", path, "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=30,
        ).stdout.strip() or None
    except Exception:
        return None


def git_runtime_sha(path):
    """Return a mount SHA only when the mounted engine checkout is clean."""
    if not path:
        return None
    try:
        status = subprocess.run(
            [
                "env", "-u", "GIT_INDEX_FILE", "git", "-C", path,
                "status", "--porcelain", "--untracked-files=all",
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if status.returncode != 0:
            return None
        if status.stdout.strip():
            raise RuntimeError(f"live engine mount is dirty: {path}")
        return git_sha(path)
    except RuntimeError:
        raise
    except Exception:
        return None


def _podman_inspect(container):
    try:
        raw = subprocess.run(
            ["podman", "inspect", container],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if raw.returncode != 0:
            return None
        return json.loads(raw.stdout)[0]
    except Exception:
        return None


def podman_info(container):
    inspected = _podman_inspect(container)
    if inspected is None:
        return None, None
    return inspected.get("Image"), inspected.get("Config", {}).get("Env", [])


def container_engine_identity(inspected, sha_resolver=git_runtime_sha):
    """Resolve a clean engine identity from the live container."""
    if inspected is None:
        return None
    mount_source = next(
        (
            mount.get("Source")
            for mount in inspected.get("Mounts", [])
            if mount.get("Destination") == "/opt/sglang"
        ),
        None,
    )
    if not mount_source:
        raise RuntimeError("live container is missing /opt/sglang mount")
    env = dict(
        entry.split("=", 1)
        for entry in inspected.get("Config", {}).get("Env", [])
        if "=" in entry
    )
    env_sha = env.get("SGLANG_ENGINE_SHA") or None
    mount_sha = sha_resolver(mount_source) if mount_source else None
    if env_sha and mount_sha and env_sha != mount_sha:
        raise RuntimeError(
            "container engine identity mismatch: "
            f"SGLANG_ENGINE_SHA={env_sha} mount={mount_source} sha={mount_sha}"
        )
    if not mount_sha:
        raise RuntimeError(f"cannot resolve engine SHA from live container mount {mount_source}")
    return {
        "engine_source": mount_source,
        "engine_sha": env_sha or mount_sha,
        "engine_sha_source": "SGLANG_ENGINE_SHA" if env_sha else "mount" if mount_sha else None,
    }


def resolve_live_engine_identity(container, inspected, sha_resolver=git_runtime_sha):
    """Fail closed when a declared live container cannot prove its mounted engine."""
    if not container:
        return None
    if inspected is None:
        raise RuntimeError(f"cannot inspect declared live container {container!r}")
    return container_engine_identity(inspected, sha_resolver=sha_resolver)


def http_json(url, path, body=None, timeout=3600):
    if body is None:
        req = urllib.request.Request(url + path)
    else:
        req = urllib.request.Request(
            url + path,
            json.dumps(body).encode(),
            {"Content-Type": "application/json"},
        )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def wilson(correct, n, z=1.96):
    if n <= 0:
        return {"low_pct": None, "high_pct": None, "method": "Wilson 95%"}
    p = correct / n
    den = 1.0 + z * z / n
    centre = (p + z * z / (2.0 * n)) / den
    half = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / den
    low = max(0.0, centre - half)
    high = min(1.0, centre + half)
    return {
        "low_pct": round(100.0 * low, 3),
        "high_pct": round(100.0 * high, 3),
        "method": "Wilson 95%",
    }


def exact_binomial_two_sided(left, right):
    """Exact two-sided binomial probability for paired discordance counts."""
    n = left + right
    if n == 0:
        return 1.0

    # Under H0, heads/tails are symmetric.  This is the probability-mass
    # definition of the exact two-sided binomial test: include outcomes whose
    # binomial coefficient is no larger than the observed outcome's coefficient.
    observed = min(left, right)
    threshold = math.comb(n, observed)
    count = sum(
        math.comb(n, k)
        for k in range(n + 1)
        if math.comb(n, k) <= threshold
    )

    getcontext().prec = 40
    probability = Decimal(count) / (Decimal(2) ** n)
    return float(min(Decimal(1), probability))


def paired_mcnemar(base_records, candidate_records, task, thinking=None, depth=None):
    """Paired exact McNemar comparison for one task and arm pair."""
    def key(record):
        if task == "long_context":
            return (
                record.get("task"),
                record.get("depth"),
                record.get("position_pct"),
                record.get("thinking"),
            )
        return (
            record.get("task"),
            record.get("id"),
            record.get("thinking"),
        )

    def index(records):
        indexed = {}
        for record in records:
            if record.get("task") != task:
                continue
            if thinking is not None and record.get("thinking") != thinking:
                continue
            if depth is not None and record.get("depth") != depth:
                continue
            record_key = key(record)
            if record_key in indexed:
                raise ValueError("duplicate paired item key: %r" % (record_key,))
            indexed[record_key] = bool(record.get("ok"))
        return indexed

    base = index(base_records)
    candidate = index(candidate_records)

    common = sorted(set(base) & set(candidate))
    both_correct = sum(base[k] and candidate[k] for k in common)
    both_wrong = sum(not base[k] and not candidate[k] for k in common)
    base_only = sum(base[k] and not candidate[k] for k in common)
    candidate_only = sum(candidate[k] and not base[k] for k in common)
    n = len(common)

    diff = (candidate_only - base_only) / n if n else 0.0
    if n:
        # For paired Bernoulli outcomes, d_i is -1, 0, or 1. This is the
        # unbiased sample variance of the paired differences, not the arm
        # accuracies treated as independent samples.
        sum_squares = candidate_only + base_only
        variance = (sum_squares - n * diff * diff) / (n - 1) if n > 1 else 0.0
        se = math.sqrt(max(0.0, variance / n))
    else:
        se = 0.0
    ci_low_pp = 100.0 * (diff - 1.96 * se)
    ci_high_pp = 100.0 * (diff + 1.96 * se)

    return {
        "n_paired": n,
        "both_correct": both_correct,
        "both_wrong": both_wrong,
        "base_correct_candidate_wrong": base_only,
        "base_wrong_candidate_correct": candidate_only,
        "candidate_minus_base_pp": round(100.0 * diff, 3),
        "ci95_difference_pp": {
            "low": round(ci_low_pp, 3),
            "high": round(ci_high_pp, 3),
            "method": "paired Wald 95%",
        },
        "mcnemar_exact_two_sided_p": round(exact_binomial_two_sided(base_only, candidate_only), 6),
    }


def chat(url, model, prompt, max_tokens, thinking):
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
        "max_tokens": max_tokens,
        "stream": False,
        "chat_template_kwargs": {"enable_thinking": thinking == "on"},
    }
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    started = time.perf_counter()
    with urllib.request.urlopen(req, timeout=3600) as r:
        response = json.loads(r.read().decode())
    elapsed = time.perf_counter() - started
    choice = response["choices"][0]
    message = choice.get("message") or {}
    content = message.get("content") or ""
    reasoning = message.get("reasoning_content") or ""
    if "</think>" in content:
        content = content.rsplit("</think>", 1)[-1].strip()
    usage = response.get("usage") or {}
    return {
        "text": content,
        "reasoning": reasoning,
        "finish_reason": choice.get("finish_reason"),
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "latency_ms": round(1000.0 * elapsed, 3),
    }


def gsm_number(text):
    text = text.replace(",", "").replace("$", "")
    matches = re.findall(r"Answer:\s*(-?\d+(?:\.\d+)?)", text)
    if not matches:
        matches = re.findall(r"-?\d+(?:\.\d+)?", text)
    return float(matches[-1]) if matches else None


def standard_items(gsm_n, mmlu_n, seed=SEED):
    gsm_path = os.path.join(DATA, "gsm8k-test.jsonl")
    mmlu_path = os.path.join(DATA, "mmlu.csv")
    if not os.path.isfile(gsm_path):
        raise FileNotFoundError(gsm_path)
    if not os.path.isfile(mmlu_path):
        raise FileNotFoundError(mmlu_path)

    with open(gsm_path, encoding="utf-8") as gsm_file:
        gsm = [json.loads(line) for line in gsm_file]
    if gsm_n > len(gsm):
        raise ValueError("GSM8K request exceeds available test items: %d > %d" % (gsm_n, len(gsm)))

    by_subject = {}
    with open(mmlu_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            by_subject.setdefault(row["Subject"], []).append(row)

    total_mmlu = sum(len(rows) for rows in by_subject.values())
    if mmlu_n > total_mmlu:
        raise ValueError("MMLU request exceeds available test items: %d > %d" % (mmlu_n, total_mmlu))

    rnd = random.Random(seed)
    remaining = {subject: list(rows) for subject, rows in by_subject.items()}
    chosen = []
    while len(chosen) < mmlu_n:
        progressed = False
        for subject in sorted(remaining):
            rows = remaining[subject]
            if rows:
                progressed = True
                index = rnd.randrange(len(rows))
                chosen.append(rows.pop(index))
                if len(chosen) >= mmlu_n:
                    break
        if not progressed:
            break

    items = []
    for i, row in enumerate(gsm[:gsm_n]):
        gold = float(row["answer"].split("####")[-1].replace(",", ""))
        prompt = (
            "Solve the problem step by step. End with a line 'Answer: <number>'.\n\n"
            + row["question"]
        )
        items.append(("gsm8k", i, prompt, 8192, gold))

    for i, row in enumerate(chosen):
        prompt = (
            row["Question"]
            + "\n\nA) " + row["A"]
            + "\nB) " + row["B"]
            + "\nC) " + row["C"]
            + "\nD) " + row["D"]
            + "\n\nAnswer with the letter only."
        )
        items.append(("mmlu", i, prompt, 8192, row["Answer"].strip()))
    return items


def make_filler_chars(chars, seed=SEED):
    chunk = (
        "Filler context segment {n:06d}: ordinary neutral background text, "
        "names, places, dates, and procedures that are unrelated to the retrieval question.\n"
    )
    rnd = random.Random(seed)
    parts = []
    n = 0
    while sum(len(x) for x in parts) < chars:
        n += 1
        # A short deterministic variation keeps adjacent filler non-identical.
        variant = rnd.randrange(1000000)
        parts.append(chunk.format(n=n) + "Variant %06d.\n" % variant)
    return "".join(parts)[:chars]


def tokenize_prompt(url, model, prompt):
    response = http_json(
        url,
        "/tokenize",
        {"model": model, "prompt": prompt},
        timeout=3600,
    )
    count = response.get("count")
    if count is None:
        raise RuntimeError("/tokenize returned no count: %r" % response)
    return int(count)


def build_needle_prompt(url, model, target_tokens, position_pct, depth_label, needle_no):
    position = position_pct / 100.0
    code = "RULER-%s-P%02d-%04d" % (depth_label.upper(), position_pct, needle_no)
    prefix = (
        "You are given a long neutral document. It contains one exact retrieval marker.\n"
        "Ignore all other details.\n"
    )
    needle = "\nMARKER: %s\n" % code
    suffix = (
        "\nQuestion: return exactly the value after 'MARKER:' with no explanation.\n"
        "Answer:\n"
    )

    fixed_chars = len(prefix) + len(needle) + len(suffix)
    filler_chars = max(1024, target_tokens * 4 - fixed_chars)
    actual = None

    for _ in range(10):
        left_chars = int(filler_chars * position)
        right_chars = filler_chars - left_chars
        prompt = (
            prefix
            + make_filler_chars(left_chars, SEED + target_tokens + needle_no)
            + needle
            + make_filler_chars(right_chars, SEED + target_tokens + needle_no + 1)
            + suffix
        )
        actual = tokenize_prompt(url, model, prompt)
        delta = actual - target_tokens
        if abs(delta) <= 8:
            break
        # A typical Qwen subword prompt is roughly four characters per token.
        filler_chars = max(1024, filler_chars - delta * 4)

    return prompt, code, actual


def run_standard(url, model, items, conc, thinking, kv_mode):
    def one(item):
        task, item_id, prompt, max_tokens, gold = item
        try:
            answer = chat(url, model, prompt, max_tokens, thinking)
        except Exception as exc:
            return {
                "task": task,
                "id": item_id,
                "thinking": thinking,
                "kv_mode": kv_mode,
                "ok": False,
                "pred": None,
                "gold": gold,
                "error": str(exc)[:300],
                "prompt_tokens": None,
                "completion_tokens": None,
                "latency_ms": None,
                "finish_reason": None,
            }

        text = answer["text"]
        if task == "gsm8k":
            pred = gsm_number(text)
            ok = pred is not None and abs(pred - gold) < 1e-6
        else:
            matches = re.findall(r"\b([ABCD])\b", text.strip().upper())
            pred = matches[-1] if matches else None
            ok = pred == gold

        return {
            "task": task,
            "id": item_id,
            "thinking": thinking,
            "kv_mode": kv_mode,
            "ok": bool(ok),
            "pred": pred,
            "gold": gold,
            "prompt_tokens": answer["prompt_tokens"],
            "completion_tokens": answer["completion_tokens"],
            "latency_ms": answer["latency_ms"],
            "finish_reason": answer["finish_reason"],
        }

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=conc) as pool:
        records = list(pool.map(one, items))
    elapsed = time.perf_counter() - started
    return records, elapsed


def run_long_context(url, model, conc, thinking, kv_mode, depths, positions):
    depth_tokens = {
        "64k": 65536,
        "128k": 131072,
        "256k": 256000,
    }
    specs = []
    for depth_label in depths:
        target = depth_tokens.get(depth_label.lower())
        if target is None:
            raise ValueError("unsupported long-context depth: %s" % depth_label)
        for position in positions:
            specs.append((depth_label.lower(), target, position))

    def one(spec):
        depth_label, target, position = spec
        try:
            prompt, gold, prompt_tokens = build_needle_prompt(
                url,
                model,
                target,
                position,
                depth_label,
                position,
            )
            answer = chat(url, model, prompt, 128, thinking)
        except Exception as exc:
            return {
                "task": "long_context",
                "id": "%s-p%02d" % (depth_label, position),
                "thinking": thinking,
                "kv_mode": kv_mode,
                "depth": depth_label,
                "position_pct": position,
                "ok": False,
                "pred": None,
                "gold": None,
                "error": str(exc)[:300],
                "prompt_tokens": None,
                "completion_tokens": None,
                "latency_ms": None,
                "finish_reason": None,
                "target_prompt_tokens": target,
            }

        text = answer["text"]
        ok = gold in text
        return {
            "task": "long_context",
            "id": "%s-p%02d" % (depth_label, position),
            "thinking": thinking,
            "kv_mode": kv_mode,
            "depth": depth_label,
            "position_pct": position,
            "ok": bool(ok),
            "pred": text[:300].strip(),
            "gold": gold,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": answer["completion_tokens"],
            "latency_ms": answer["latency_ms"],
            "finish_reason": answer["finish_reason"],
            "target_prompt_tokens": target,
        }

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=conc) as pool:
        records = list(pool.map(one, specs))
    elapsed = time.perf_counter() - started
    return records, elapsed


def summarize_records(records, task, thinking=None, depth=None):
    selected = [r for r in records if r["task"] == task]
    if thinking is not None:
        selected = [r for r in selected if r.get("thinking") == thinking]
    if depth is not None:
        selected = [r for r in selected if r.get("depth") == depth]
    n = len(selected)
    correct = sum(bool(r.get("ok")) for r in selected)
    errors = sum("error" in r for r in selected)
    acc_pct = round(100.0 * correct / n, 3) if n else None
    return {
        "correct": correct,
        "n": n,
        "acc_pct": acc_pct,
        "ci95": wilson(correct, n),
        "errors": errors,
    }


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_csv_depths(value):
    result = []
    for item in value.split(","):
        item = item.strip().lower()
        if item:
            result.append(item)
    return result


def parse_csv_positions(value):
    result = []
    for item in value.split(","):
        item = item.strip()
        if item:
            result.append(int(item))
    return result


def main():
    parser = argparse.ArgumentParser(description="GSM8K/MMLU/long-context accuracy")
    parser.add_argument("url", nargs="?", default=None)
    parser.add_argument("model", nargs="?", default=None)
    parser.add_argument("out_jsonl", nargs="?", default=None)
    parser.add_argument("out_json", nargs="?", default=None)
    parser.add_argument("gsm_n", nargs="?", type=int, default=None)
    parser.add_argument("mmlu_n", nargs="?", type=int, default=None)
    parser.add_argument("conc", nargs="?", type=int, default=None)

    parser.add_argument("--url", dest="url_opt")
    parser.add_argument("--model", dest="model_opt")
    parser.add_argument("--out-jsonl", dest="out_jsonl_opt")
    parser.add_argument("--out-json", dest="out_json_opt")
    parser.add_argument("--gsm8k-n", dest="gsm_n_opt", type=int)
    parser.add_argument("--mmlu-n", dest="mmlu_n_opt", type=int)
    parser.add_argument("--conc", dest="conc_opt", type=int)

    parser.add_argument("--thinking", choices=("on", "off", "both"), default="on")
    parser.add_argument("--kv-mode", choices=("fp8", "nvfp4", "auto"), default="auto")
    parser.add_argument("--long-context", action="store_true")
    parser.add_argument("--depths", default="64k,128k,256k")
    parser.add_argument("--positions", default="10,50,90")
    parser.add_argument("--long-thinking", choices=("on", "off"), default="off")
    parser.add_argument("--cache-state", choices=("cold", "warm", "unknown"), default="unknown")
    parser.add_argument("--checkpoint", default="/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local")
    parser.add_argument("--engine", default="/srv/community-repos/speedy-wt/A05")
    parser.add_argument(
        "--container",
        default="speedy-prod",
        help="live Podman container; pass an empty value only for explicit remote runs",
    )
    parser.add_argument("--repo", default="/srv/community-repos/speedy-luni-sglang-rtx6000")
    parser.add_argument("--seed", type=int, default=SEED)

    args = parser.parse_args()

    url = args.url_opt or args.url or "http://127.0.0.1:30000"
    model = args.model_opt or args.model or "qwen3.8-flash-next"
    out_jsonl = args.out_jsonl_opt or args.out_jsonl
    out_json = args.out_json_opt or args.out_json
    gsm_n = args.gsm_n_opt or args.gsm_n or 1319
    mmlu_n = args.mmlu_n_opt or args.mmlu_n or 1000
    conc = args.conc_opt or args.conc or 8

    if not out_jsonl or not out_json:
        parser.error("out-jsonl and out-json are required")

    thinking_modes = ["on", "off"] if args.thinking == "both" else [args.thinking]
    kv_mode = args.kv_mode

    os.makedirs(os.path.dirname(out_jsonl) or ".", exist_ok=True)

    items = standard_items(gsm_n, mmlu_n, args.seed)
    all_records = []
    runtime = {"standard": {}, "long_context": {}}

    overall_started = time.perf_counter()
    for thinking in thinking_modes:
        records, elapsed = run_standard(url, model, items, conc, thinking, kv_mode)
        all_records.extend(records)
        runtime["standard"][thinking] = round(elapsed, 3)
        for task in ("gsm8k", "mmlu"):
            score = summarize_records(records, task)
            print("%s %s: %d/%d (%.2f%%)" % (thinking, task, score["correct"], score["n"], score["acc_pct"] or 0.0))

    if args.long_context:
        depths = parse_csv_depths(args.depths)
        positions = parse_csv_positions(args.positions)
        long_records, elapsed = run_long_context(
            url,
            model,
            conc,
            args.long_thinking,
            kv_mode,
            depths,
            positions,
        )
        all_records.extend(long_records)
        runtime["long_context"][args.long_thinking] = round(elapsed, 3)
        for depth in depths:
            score = summarize_records(long_records, "long_context", depth=depth)
            print("%s long_context %s: %d/%d (%.2f%%)" % (
                args.long_thinking,
                depth,
                score["correct"],
                score["n"],
                score["acc_pct"] or 0.0,
            ))

    wall_seconds = round(time.perf_counter() - overall_started, 3)

    with open(out_jsonl, "w", encoding="utf-8") as f:
        for record in all_records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    scores = {}
    for thinking in thinking_modes:
        scores[thinking] = {
            "gsm8k": summarize_records(all_records, "gsm8k", thinking=thinking),
            "mmlu": summarize_records(all_records, "mmlu", thinking=thinking),
        }

    long_context_summary = None
    if args.long_context:
        depths = parse_csv_depths(args.depths)
        long_context_summary = {
            args.long_thinking: {
                depth: summarize_records(all_records, "long_context", thinking=args.long_thinking, depth=depth)
                for depth in depths
            }
        }

    template = os.path.join(args.checkpoint, "chat_template.jinja")
    template_sha = sha256(template) if os.path.isfile(template) else None

    server_info = None
    try:
        raw = http_json(url, "/get_server_info", timeout=30)
        relevant = (
            "model_path", "served_model_name", "context_length", "kv_cache_dtype",
            "page_size", "max_running_requests", "max_total_tokens", "mem_fraction_static",
            "mamba_ssm_dtype", "mamba_backend", "attention_backend", "prefill_attention_backend",
            "decode_attention_backend", "enable_mixed_chunk", "speculative_algorithm",
            "speculative_num_steps", "speculative_num_draft_tokens", "speculative_adaptive",
            "cuda_graph_config",
        )
        server_info = {key: raw[key] for key in relevant if key in raw}
    except Exception:
        server_info = None

    inspected = _podman_inspect(args.container) if args.container else None
    live_engine = resolve_live_engine_identity(args.container, inspected)
    image_id = inspected.get("Image") if inspected else None
    env_entries = inspected.get("Config", {}).get("Env", []) if inspected else []
    relevant_env = []
    for entry in env_entries or []:
        key = entry.split("=", 1)[0]
        if key.startswith(("SPEEDY_", "LAB_", "SGLANG_", "MAMBA_", "DISPLAY_", "GPU_MEMORY_")):
            relevant_env.append(entry)

    gsm_path = os.path.join(DATA, "gsm8k-test.jsonl")
    mmlu_path = os.path.join(DATA, "mmlu.csv")

    result = {
        "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "scores": scores,
        "long_context": long_context_summary,
        "runtime": {
            "wall_seconds": wall_seconds,
            **runtime,
        },
        "identity": {
            "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "url": url,
            "model_served": model,
            "method": "gsm8k-full-1319/mmlu-subject-stratified/needle-ruler; greedy; chat_template_jinja",
            "thinking_modes": thinking_modes,
            "long_thinking": args.long_thinking if args.long_context else None,
            "kv_mode": kv_mode,
            "gsm8k_n": gsm_n,
            "mmlu_n": mmlu_n,
            "mmlu_seed": args.seed,
            "concurrency": conc,
            "cache_state": args.cache_state,
            "checkpoint": args.checkpoint,
            "chat_template_sha256": template_sha,
            "data_sha256": {
                "gsm8k_test_jsonl": sha256(gsm_path) if os.path.isfile(gsm_path) else None,
                "mmlu_csv": sha256(mmlu_path) if os.path.isfile(mmlu_path) else None,
            },
            "repo_sha": git_sha(args.repo),
            "engine_sha": (
                live_engine["engine_sha"] if live_engine and live_engine["engine_sha"]
                else git_sha(args.engine)
            ),
            "engine_source": live_engine["engine_source"] if live_engine else args.engine,
            "engine_sha_source": (
                live_engine["engine_sha_source"] if live_engine and live_engine["engine_sha"]
                else "cli-engine"
            ),
            "container": args.container,
            "image_id": image_id,
            "relevant_container_env": sorted(relevant_env),
            "server_info": server_info,
            "requested_depths": parse_csv_depths(args.depths) if args.long_context else [],
            "requested_positions": parse_csv_positions(args.positions) if args.long_context else [],
        },
    }

    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result["scores"], sort_keys=True))
    print("accuracy: %s" % out_json)
    print("per-item: %s" % out_jsonl)


if __name__ == "__main__":
    main()
