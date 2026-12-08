#!/usr/bin/env python3
"""Behavioral parity gate: compare GPU kernel inventories of two torch-profiler traces.

Flags kernels present in the reference but missing/rarer in the candidate (dropped
features), new kernels, and per-family time deltas. Names are normalized by
stripping template args and hash suffixes so equivalent builds compare equal.
"""
import argparse, glob, gzip, json, re, sys
from collections import defaultdict

def norm(n):
    n = re.sub(r"_[0-9a-f]{16,}(_sm_\d+a?)?", "", n)
    if n.startswith("_ZN"):
        m = re.findall(r"\d+([A-Za-z_][A-Za-z0-9_]*)", n[:200]); n = "::".join(m[:4])
    n = n.split("<")[0].split("(")[0]
    return n.replace("void ", "").strip()

def load(path):
    f = path if path.endswith(".gz") else glob.glob(path + "/*.json.gz")[0]
    d = json.load(gzip.open(f)); agg = defaultdict(lambda: [0, 0.0])
    for e in d["traceEvents"]:
        if e.get("ph") == "X" and e.get("cat") == "kernel":
            a = agg[norm(e["name"])]; a[0] += 1; a[1] += e["dur"]
    return agg

ap = argparse.ArgumentParser(); ap.add_argument("ref"); ap.add_argument("cand")
ap.add_argument("--min-ms", type=float, default=2.0); ap.add_argument("--waive", default="")
a = ap.parse_args(); R, C = load(a.ref), load(a.cand)
waived = {l.split()[0] for l in open(a.waive) if l.strip() and not l.startswith("#")} if a.waive else set()
fail = 0
print(f"ref busy {sum(v[1] for v in R.values())/1e3:.1f} ms, cand busy {sum(v[1] for v in C.values())/1e3:.1f} ms")
for k in sorted(set(R) | set(C), key=lambda k: -abs(C.get(k, [0,0])[1] - R.get(k, [0,0])[1])):
    r, c = R.get(k, [0, 0.0]), C.get(k, [0, 0.0]); d = (c[1] - r[1]) / 1e3
    tag = None
    if r[0] and not c[0] and r[1] / 1e3 >= a.min_ms: tag = "MISSING"
    elif c[0] and not r[0] and c[1] / 1e3 >= a.min_ms: tag = "NEW"
    elif r[0] and c[0] and abs(d) >= a.min_ms and (c[1]/c[0]) > 1.15 * (r[1]/r[0]): tag = "SLOWER"
    if tag:
        w = k in waived; fail += (tag != "NEW") and not w
        print(f"{tag:8s}{' (waived)' if w else '':9s} {d:+8.1f} ms  n {r[0]:6d}->{c[0]:6d}  {k[:90]}")
print("RESULT", "FAIL" if fail else "PASS", fail); sys.exit(1 if fail else 0)
