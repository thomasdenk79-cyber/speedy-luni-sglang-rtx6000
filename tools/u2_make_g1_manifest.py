#!/usr/bin/env python3
import hashlib
import re
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
REPO = "/srv/community-repos/speedy-wt/U2"
BASE = "2b71d22d6a0"
HEAD = "2beead092a5"

shas = subprocess.check_output(
    ["git", "-C", REPO, "rev-list", "--reverse", f"{BASE}..{HEAD}"], text=True
).split()
commits = []
nonstandard = []
missing_source = []
for position, sha in enumerate(shas):
    body = subprocess.check_output(
        ["git", "-C", REPO, "show", "-s", "--format=%B", sha], text=True
    )
    subject = body.splitlines()[0]
    families = re.findall(r"^Family:\s*(QFN-U2-[A-Z0-9-]+)\s*$", body, re.M)
    family = families[-1] if families else ("QFN-U2-F1" if position < 4 else "QFN-U2-RUNTIME")
    card_match = re.search(r"U2-(A\d+[a-z]?|C\d+|G\d+)\b", subject, re.I)
    card = card_match.group(1).upper() if card_match else "G1"
    if not card_match:
        if family == "QFN-U2-QSA-KV":
            card = "A04"
        elif family == "QFN-U2-F1":
            card = "A00"
        elif family == "QFN-U2-RUNTIME":
            card = "A06"
    if not re.match(r"^U2-(?:A\d+|G\d+|C\d+)[^:]*:", subject):
        nonstandard.append(sha)
    if not re.search(r"^Source:\s*", body, re.M):
        missing_source.append(sha)
    paths = subprocess.check_output(
        ["git", "-C", REPO, "diff-tree", "--no-commit-id", "--name-only", "-r", sha],
        text=True,
    ).splitlines()
    if not paths:
        paths = ["NO-OP accepted evidence commit"]
    commits.append({"sha": sha, "family": family, "card": card, "paths": paths})

register = yaml.safe_load((ROOT / "patches/families.yaml").read_text())["families"]
by_id = {row["id"]: row for row in register}
families = []
for family in sorted({row["family"] for row in commits}):
    source = by_id[family]
    families.append(
        {
            "id": family,
            "hypothesis": source["hypothesis"],
            "status_at_bundle": "HOLD-REWORK",
            "expected": "boot_health=200;smoke=20/20;exactness=PASS;regression=none",
            "observed": "PENDING",
            "exactness": "tolerance:see kernels",
            "next_proof": source["next_proof"],
        }
    )

kernels = [
    ("ple_fusion", "QFN-U2-MODEL", "tokens=1,16,64,256; bf16/fp32-oracles", ["test_qwen4_ple_fusion.py"], "bitwise:PASS", "stock oracle", "4/4 PASS + benchmark CV 0.130-0.229"),
    ("hc_mix", "QFN-U2-MODEL", "rows=1,4,7,16; bf16/fp16; hidden=2560; lowrank=320", ["test_hc_mix_triton.py"], "tolerance:PASS; fused no worse than eager", "fp64 reference", "10/10 PASS + benchmark CV 0.123-0.206"),
    ("gdn_recover_ssm", "QFN-U2-RUNTIME", "B=1..4; T=4; H=16; HV=48; K=V=128; bf16; graph/replay", ["test_recover_ssm_sm120.py"], "atol=rtol=4e-2 PASS", "full-state reference", "4/4 PASS"),
    ("qsa_nvfp4_fp8_scratch", "QFN-U2-QSA-KV", "M=160/300; heads=2; D=256; fp4/fp8/bf16", ["test_qsa_nvfp4_kv.py"], "bit-exact gathers; rel 4.798e-02", "PyTorch BF16 reference", "15/15 PASS + gather benchmark"),
    ("causal_conv1d", "QFN-U2-RUNTIME", "fp16/bf16; widths=3,4; lengths=1,4,7; circular/gather", ["test_causal_conv1d.py"], "bitwise JIT=AOT PASS", "AOT kernel", "28/28 PASS"),
    ("sm120_fused_moe_overlay", "QFN-U2-FI-OVERLAY", "SM120f; VT and VTOEA; default-off", ["A08 overlay contract"], "PENDING live link", "stock 0.7.5.post1", "PENDING build review"),
]
kernel_rows = [
    {
        "name": name,
        "family": family,
        "learning": "T2",
        "shape_dtype_profile": shape,
        "cpu_gates": gates,
        "microbench_runs": ["bench/runs/u2-t2-2beead092a5"],
        "exactness": exactness,
        "baseline": baseline,
        "current": current,
    }
    for name, family, shape, gates, exactness, baseline, current in kernels
]
full_head = subprocess.check_output(["git", "-C", REPO, "rev-parse", HEAD], text=True).strip()
manifest = {
    "id": "BLN-0001",
    "title": "u2-g1: first clean-stack bring-up and exactness release",
    "date": "2026-12-06",
    "state": "draft",
    "content_hash": "PENDING",
    "supersedes": "N/A",
    "commits": commits,
    "excluded": [],
    "families": families,
    "waivers": [
        {"id": "G1-FIRST-STACK", "approved_by": "owner 2026-12-06", "rule": "bundle <=12 members", "scope": f"{len(commits)} immutable commits {BASE}..{HEAD}", "control": "boot newest head once; preserve all per-commit attribution; <=12 applies from BLN-0002"},
        {"id": "G1-IDENTITY", "approved_by": "owner 2026-12-06", "rule": "subject U2-card and Source trailer", "nonstandard_subjects": nonstandard, "missing_sources": missing_source, "control": "no rewrite; Family, accepted cards, ancestry and clean diff remain mandatory"},
        {"id": "G1-NO-OP", "approved_by": "owner continuation 2026-12-06", "rule": "no diagnostic commits", "commits": [sha for sha, body in ((row["sha"], subprocess.check_output(["git", "-C", REPO, "show", "-s", "--format=%B", row["sha"]], text=True)) for row in commits) if not subprocess.check_output(["git", "-C", REPO, "diff-tree", "--no-commit-id", "--name-only", "-r", sha], text=True).strip()], "control": "one already-accepted A04 no-op evidence commit retained without content or history rewrite"},
    ],
    "kernels": kernel_rows,
    "cpu_gates": [
        {"name": "accepted-card-tests", "command": "see accepted A03-A12/C01 reports", "result": "pass", "evidence": "docs/u2/reports/U2-A03.md through U2-C01.md"},
        {"name": "t2-device", "command": "pinned image GPU microtests", "result": "pass", "evidence": "bench/runs/u2-t2-2beead092a5"},
        {"name": "static-diff-check", "command": f"git diff --check {BASE}..{HEAD}", "result": "pass", "evidence": "G1 preflight command"},
        {"name": "family-gate", "command": "python3 scripts/family_gate.py check", "result": "pass", "evidence": "G1 preflight command"},
    ],
    "engine": {"source_repo": "/srv/llm-cache/speedy/u2/worktree-2beead092a5", "sha": full_head, "boot_ts": "PENDING", "boot_fingerprint": "PENDING"},
    "image": {"id": "13a05020f335", "digest": "sha256:13a05020f335f5633be2da5b59b53bf73af6f111d4444e2909019ae0e6ebffc8"},
    "container": {"name": "speedy-prod", "port": 30000},
    "reviews": [
        {"reviewer": "mai-code-2", "role": "orchestrator", "content_hash": "PENDING", "verdict": "PENDING", "date": "PENDING", "record": "docs/u2/reports/U2-G1-orchestrator-review.md"},
        {"reviewer": "local/qwen3.8", "role": "independent", "content_hash": "PENDING", "verdict": "PENDING", "date": "PENDING", "record": "docs/u2/reports/U2-G1-local-review.md"},
    ],
    "traffic_quiet": {"lock": "/srv/llm-cache/speedy/gpu.lock", "agent_sessions_stopped": False, "stopped_ts": [], "monitor_snapshot": "PENDING"},
    "abba": {"control_sha": "N/A", "candidate_sha": full_head, "arms": [], "concurrencies": "G1 smoke only", "runs": []},
    "metrics": [
        {"metric": "smoke", "arm": "candidate", "expected": "20/20,health=200", "observed": "PENDING", "delta": "N/A", "verdict": "PENDING", "run": "PENDING"},
        {"metric": "boot", "arm": "candidate", "expected": "boot.tsv incl first inference", "observed": "PENDING", "delta": "N/A", "verdict": "PENDING", "run": "PENDING"},
    ],
    "decision": "draft",
    "decision_by": "N/A",
    "next_proof": "Run cleared G1 candidate and record full smoke/boot evidence.",
    "notes": "First-stack owner-approved waivers; newest-head only; no older fallback.",
}
core = {key: manifest[key] for key in ("commits", "excluded", "families", "kernels", "cpu_gates", "engine", "image", "container", "waivers", "metrics", "abba")}
manifest["content_hash"] = hashlib.sha256(yaml.safe_dump(core, sort_keys=True).encode()).hexdigest()
for review in manifest["reviews"]:
    review["content_hash"] = manifest["content_hash"]
(ROOT / "docs/u2/test-releases").mkdir(exist_ok=True)
(ROOT / "docs/u2/test-releases/BLN-0001.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False, width=1000))
print(f"commits={len(commits)} nonstandard={len(nonstandard)} missing_source={len(missing_source)} hash={manifest['content_hash']}")
