#!/usr/bin/env python3
"""Gate for patches/families.yaml and for commits landing on speedy/next|main|u2/next.

  family_gate.py check                       validate the register
  family_gate.py land --engine REPO OLD NEW  every commit in OLD..NEW must carry a
                                             "Family: QFN-..." trailer of an ACCEPT family,
                                             pass `git diff --check`, and not be a debug commit
Exit 1 on any violation (fail closed).
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
REGISTER = ROOT / "patches" / "families.yaml"
STATUSES = {"WIP", "HOLD-REWORK", "ACCEPT", "DROP"}
DEBUG_SUBJECT = re.compile(r"\b(diagnos\w*|instrument\w*|inspect\w*|debug|trace only|observe)\b", re.I)


def load():
    return yaml.safe_load(REGISTER.read_text(encoding="utf-8"))["families"]


def check(families):
    errors, seen = [], set()
    for f in families:
        fid = f.get("id", "?")
        if fid in seen:
            errors.append(f"{fid}: duplicate id")
        seen.add(fid)
        st = f.get("status")
        if st not in STATUSES:
            errors.append(f"{fid}: status {st!r} not in {sorted(STATUSES)}")
        if st == "HOLD-REWORK" and not (f.get("hypothesis") and f.get("next_proof")):
            errors.append(f"{fid}: HOLD-REWORK needs hypothesis and next_proof")
        if st == "DROP":
            if f.get("reason") not in ("correctness", "concept"):
                errors.append(f"{fid}: DROP only for correctness|concept (got {f.get('reason')!r}); use HOLD-REWORK")
            if not (f.get("judge") and f.get("evidence")):
                errors.append(f"{fid}: DROP needs judge and evidence")
        if st == "ACCEPT":
            ev = ROOT / str(f.get("evidence", ""))
            ident = ev / "benchmark-identity.json" if ev.is_dir() else ev
            try:
                sha = json.loads(ident.read_text())["engine"]["source_repo"]["sha"]
            except (OSError, KeyError, ValueError):
                errors.append(f"{fid}: ACCEPT needs evidence dir with benchmark-identity.json")
                continue
            if not f.get("head") or not sha.startswith(str(f["head"])):
                errors.append(f"{fid}: evidence measured {sha[:12]}, family head is {f.get('head')}")
    return errors


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)


def land(families, repo, old, new):
    accepted = {f["id"] for f in families if f.get("status") == "ACCEPT"}
    errors = []
    new_commit = git(repo, "rev-parse", "--verify", f"{new}^{{commit}}")
    if new_commit.returncode != 0:
        return [f"new revision {new!r} does not exist: {new_commit.stderr.strip() or 'git rev-parse failed'}"]
    new_rev = new_commit.stdout.strip()

    if set(old) == {"0"}:
        rng = new_rev
    else:
        old_commit = git(repo, "rev-parse", "--verify", f"{old}^{{commit}}")
        if old_commit.returncode != 0:
            return [f"old revision {old!r} does not exist: {old_commit.stderr.strip() or 'git rev-parse failed'}"]
        old_rev = old_commit.stdout.strip()
        if git(repo, "merge-base", "--is-ancestor", old_rev, new_rev).returncode != 0:
            return [f"non-fast-forward: {old_rev[:12]} is not an ancestor of {new_rev[:12]}"]
        rng = f"{old_rev}..{new_rev}"

    upstream_ref = git(repo, "rev-parse", "-q", "--verify", "refs/remotes/upstream/main")
    upstream = ["--not", "refs/remotes/upstream/main"] if upstream_ref.returncode == 0 else []
    listed = git(repo, "rev-list", "--no-merges", rng, *upstream)
    if listed.returncode != 0:
        return [f"git rev-list failed for {rng}: {listed.stderr.strip() or 'unknown error'}"]

    for sha in listed.stdout.split():
        message = git(repo, "log", "-1", "--format=%B", sha)
        if message.returncode != 0:
            errors.append(f"{sha[:12]}: git log failed: {message.stderr.strip() or 'unknown error'}")
            continue
        msg = message.stdout
        subject = msg.splitlines()[0] if msg else ""
        fam = re.findall(r"^Family:\s*(QFN-\S+)\s*$", msg, re.M)
        if not fam:
            errors.append(f"{sha[:12]} {subject!r}: missing 'Family: QFN-...' trailer")
        elif fam[0] not in accepted:
            errors.append(f"{sha[:12]}: family {fam[0]} is not ACCEPT in patches/families.yaml")
        if DEBUG_SUBJECT.search(subject):
            errors.append(f"{sha[:12]} {subject!r}: diagnostic commit must not land")
        diff_check = git(repo, "diff-tree", "--check", "--no-commit-id", "--root", "-r", sha)
        if diff_check.returncode != 0:
            errors.append(f"{sha[:12]}: git diff-tree failed: {diff_check.stderr.strip() or 'unknown error'}")
        elif diff_check.stdout.strip():
            errors.append(f"{sha[:12]}: git diff --check fails")
    return errors


def main():
    families = load()
    errors = check(families)
    if len(sys.argv) >= 2 and sys.argv[1] == "land":
        args = sys.argv[2:]
        repo = args[args.index("--engine") + 1] if "--engine" in args else "."
        old, new = [a for a in args if not a.startswith("--") and a != repo][-2:]
        errors += land(families, repo, old, new)
    for e in errors:
        print(f"family_gate: {e}", file=sys.stderr)
    if not errors:
        print(f"family_gate: OK ({len(families)} families)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
