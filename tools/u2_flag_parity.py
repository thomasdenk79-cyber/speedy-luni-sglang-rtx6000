#!/usr/bin/env python3
"""U2 feature-activation parity gate.

Two checks, both fail-closed:
  env      every SGLANG_*/FLASHINFER_* variable the launcher sets for the live
           engine must have at least one reader in the engine source tree;
           a set-but-unread flag is a silently dropped feature.
  markers  every activation marker the control (A05) logs at startup must
           also appear in the candidate log, unless explicitly waived.

Usage:
  tools/u2_flag_parity.py env --engine <tree> --env-file <KEY=VALUE lines> [--waive FILE]
  tools/u2_flag_parity.py markers --control <server.log> --candidate <server.log> [--waive FILE]

Waiver file: one `NAME  reason` per line; `#` comments allowed. A waiver must
name a reason (for example `HiCache: U2-5`, `lossy: U2-4`, `read by C++`).
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

READ_PATTERN = (
    r"environ|getenv|envs\.|EnvBool|EnvInt|EnvStr|EnvFloat|_env\(|"
    r"_flag_enabled|get_bool_env|get_int_env|env\.get|env\["
)
SOURCE_DIRS = ("python", "flashinfer-vt", "flashinfer-vtoea", "sgl-kernel")
MARKERS = {
    "draft-moe-gemv": r"draft MoE GEMV enabled",
    "gdn-aot": r"\[gdn-aot\] \S+ \S+: hit",
    "ple-side-stream": r"PLE side stream: on",
    "qsa-index-key-ring": r"QSA pending index-key ring allocation",
    "spec-sparse-rs": r"SGLANG_OPT_SPEC_SPARSE_RS on",
    "draft-extend-lens": r"SGLANG_OPT_DRAFT_EXTEND_LENS on",
    "draft-step-fused-conf": r"SGLANG_OPT_DRAFT_STEP_FUSED_CONF=1",
    "draft-tail": r"SGLANG_OPT_DRAFT_TAIL on",
    "c1-confidence-channel": r"C1 draft-confidence channel enabled",
    "qsa-mtp-index-sharing": r"QSA MTP index sharing enabled",
    "mtp-draft-prefetch": r"MTP draft prefetch:",
    "shared-draft-embed": r"MTP draft embed_tokens / lm_head are placeholders",
    "nvfp4-draft-lm-head-cache": r"NVFP4 draft lm_head: loaded packed weight from cache",
    "two-d-tree": r"2-D tree: dl=1",
    "cake-load-failure": r"QSA_NVFP4_DECODE=cake skipped",
}
NEGATIVE = {"cake-load-failure"}


def load_waivers(path):
    waived = {}
    if not path:
        return waived
    for line in Path(path).read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        name, _, reason = line.partition(" ")
        if not reason.strip():
            raise SystemExit(f"waiver without reason: {name}")
        waived[name] = reason.strip()
    return waived


def check_env(args):
    engine = Path(args.engine)
    roots = [str(engine / d) for d in SOURCE_DIRS if (engine / d).is_dir()]
    waived = load_waivers(args.waive)
    rows = []
    for line in Path(args.env_file).read_text().splitlines():
        if "=" not in line or not re.match(r"^(SGLANG|FLASHINFER)_", line):
            continue
        name, value = line.split("=", 1)
        hits = subprocess.run(
            ["grep", "-rn", "--include=*.py", "--include=*.sh", "--include=*.cu",
             "--include=*.cpp", "--include=*.h", "-w", name, *roots],
            capture_output=True, text=True,
        ).stdout.splitlines()
        quoted = re.compile(
            rf"[\"']{name}[\"']|envs\.{name}\b|\b{name}\s*=\s*Env|getenv\(\s*\"{name}"
        )
        readers = [
            h for h in hits
            if "/test/" not in h.split(":", 1)[0]
            and not h.split(":", 2)[-1].lstrip().startswith("#")
            and (quoted.search(h) or re.search(READ_PATTERN, h))
        ]
        status = "read" if readers else ("waived" if name in waived else "UNREAD")
        rows.append({"name": name, "value": value, "status": status,
                     "readers": len(readers), "waiver": waived.get(name)})
    return rows


def check_markers(args):
    waived = load_waivers(args.waive)
    control = Path(args.control).read_text(errors="replace")
    candidate = Path(args.candidate).read_text(errors="replace")
    rows = []
    for name, pattern in MARKERS.items():
        in_a = bool(re.search(pattern, control))
        in_b = bool(re.search(pattern, candidate))
        if name in NEGATIVE:
            status = ("waived" if name in waived else "PRESENT") if in_b else "ok"
        elif in_a and not in_b:
            status = "waived" if name in waived else "MISSING"
        else:
            status = "ok"
        rows.append({"marker": name, "control": in_a, "candidate": in_b,
                     "status": status, "waiver": waived.get(name)})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    env = sub.add_parser("env")
    env.add_argument("--engine", required=True)
    env.add_argument("--env-file", required=True)
    env.add_argument("--waive")
    markers = sub.add_parser("markers")
    markers.add_argument("--control", required=True)
    markers.add_argument("--candidate", required=True)
    markers.add_argument("--waive")
    args = parser.parse_args()
    rows = check_env(args) if args.cmd == "env" else check_markers(args)
    bad = [r for r in rows if r["status"] in ("UNREAD", "MISSING", "PRESENT")]
    print(json.dumps({"check": args.cmd, "failures": len(bad), "rows": rows}, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
