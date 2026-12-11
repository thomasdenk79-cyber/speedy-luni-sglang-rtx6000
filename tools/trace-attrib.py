#!/usr/bin/env python3
"""Attribute GPU kernel time in a torch-profiler trace (U2-37g).

Usage: trace-attrib.py TRACE.json[.gz] [--top 30] [--json OUT]

Reports GPU busy time per category (MoE, dense GEMM, attention/QSA, GDN,
norm/elementwise, sampling, memcpy, other), the top kernels, and the GPU
idle share inside the profiled window (proxy for CPU/scheduler overhead).
Categories are name-regex heuristics; unmatched kernels stay in "other" and
are listed so the rules can be refined instead of silently misattributed.
"""
import argparse
import gzip
import json
import re
from collections import defaultdict

CATS = [
    # order matters: first match wins; specific GEMM families before generic "flashinfer"
    ("moe", r"GroupProblemShape|moe|expert|fused_experts|topk_softmax|align_block|grouped_gemm|trtllm_fp4_block|cutlass_fused|finalizeMoe|ExpertMaps|doActivationKernel|router"),
    ("dense_gemm", r"Mxfp8Gemm|mxfp8_quantize|MXFP8Quantize|gemm|gemv|nvjet|cublas|matmul|w8a16|w4a16|scaled_mm|splitk"),
    ("hc_mix", r"_hc_|hc_combine|hc_mix"),
    ("gdn_conv", r"gdn|gated_delta|delta_rule|chunk_|fla_|causal_conv|short_conv|recurrent|qkvzba"),
    ("attention_qsa", r"qsa|mqa|batch_decode|batch_prefill|BatchDecode|BatchPrefill|attention|attn|paged|merge_state"),
    ("sampling_lmhead", r"sample|sampling|argmax|top_k|topk|top_p|softmax|logits|lm_head|vocab|mask_tail"),
    ("norm_elementwise", r"norm|rms|silu|gelu|act_and_mul|elementwise|vectorized|unrolled|reduce|copy_kernel|fill|cat|index|gather|scatter|add"),
    ("memcpy", r"^memcpy|^memset|Memcpy|Memset"),
]
CAT_RE = [(n, re.compile(p, re.I)) for n, p in CATS]


def load(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt") as f:
        return json.load(f)


def categorize(name):
    for n, r in CAT_RE:
        if r.search(name):
            return n
    return "other"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("trace")
    ap.add_argument("--top", type=int, default=30)
    ap.add_argument("--json")
    a = ap.parse_args()
    ev = load(a.trace)
    ev = ev.get("traceEvents", ev) if isinstance(ev, dict) else ev
    kern = [e for e in ev if e.get("ph") == "X" and e.get("cat") in ("kernel", "gpu_memcpy", "gpu_memset")]
    if not kern:
        raise SystemExit("no GPU kernel events in trace (CUPTI/GPU activity missing?)")
    t0 = min(e["ts"] for e in kern)
    t1 = max(e["ts"] + e.get("dur", 0) for e in kern)
    window = t1 - t0
    # union of busy intervals (overlapping streams counted once)
    iv = sorted((e["ts"], e["ts"] + e.get("dur", 0)) for e in kern)
    busy, cs, ce = 0.0, iv[0][0], iv[0][1]
    for s, e in iv[1:]:
        if s > ce:
            busy += ce - cs
            cs, ce = s, e
        else:
            ce = max(ce, e)
    busy += ce - cs
    by_cat = defaultdict(float)
    by_kern = defaultdict(lambda: [0.0, 0])
    for e in kern:
        n = e.get("name", "?")
        d = e.get("dur", 0)
        by_cat[categorize(n)] += d
        by_kern[n][0] += d
        by_kern[n][1] += 1
    tot = sum(by_cat.values())
    out = {
        "trace": a.trace,
        "window_us": window,
        "gpu_busy_us": busy,
        "gpu_idle_share": 1 - busy / window if window else None,
        "kernel_sum_us": tot,
        "categories": {k: {"us": v, "share": v / tot} for k, v in sorted(by_cat.items(), key=lambda x: -x[1])},
        "top_kernels": [
            {"name": n[:160], "us": v[0], "calls": v[1], "share": v[0] / tot, "cat": categorize(n)}
            for n, v in sorted(by_kern.items(), key=lambda x: -x[1][0])[: a.top]
        ],
    }
    print(f"window {window/1e3:.1f} ms  gpu busy {busy/1e3:.1f} ms  idle {out['gpu_idle_share']*100:.1f} %")
    for k, v in out["categories"].items():
        print(f"  {k:18s} {v['us']/1e3:9.1f} ms  {v['share']*100:5.1f} %")
    print("top kernels:")
    for t in out["top_kernels"]:
        print(f"  {t['share']*100:5.1f} %  {t['calls']:6d}x  [{t['cat']}] {t['name'][:110]}")
    if a.json:
        with open(a.json, "w") as f:
            json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
