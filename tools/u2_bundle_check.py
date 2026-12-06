#!/usr/bin/env python3
"""Fail-closed structural checks for one U2 GPU bundle manifest."""
import argparse
import hashlib
import re
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
REQUIRED_REVIEWERS = {"mai-code-2", "local/qwen3.8"}


def git(repo: str, *args: str) -> str:
    return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()


def check(path: Path) -> int:
    bundle = yaml.safe_load(path.read_text())
    repo = "/srv/community-repos/speedy-wt/U2"
    head = bundle["engine"]["sha"]
    if not re.fullmatch(r"[0-9a-f]{40}", head):
        raise ValueError("engine.sha must be full 40-hex")
    git(repo, "cat-file", "-e", head + "^{commit}")
    member_shas = [row["sha"] for row in bundle["commits"]]
    if len(member_shas) != len(set(member_shas)):
        raise ValueError("duplicate commit member")
    source_repo = bundle["engine"]["source_repo"]
    immutable = re.fullmatch(
        r"/srv/llm-cache/speedy/u2/worktree-[0-9a-f]{11}", source_repo
    )
    if not immutable and source_repo != "/srv/community-repos/speedy-wt/U2":
        raise ValueError("unrecognized engine worktree")
    if member_shas[-1] != head:
        raise ValueError("tip mismatch")
    actual = git(repo, "rev-list", "--reverse", "2b71d22d6a0.." + head).splitlines()
    if member_shas != actual:
        raise ValueError("member list is not exact base..head")
    register = yaml.safe_load((ROOT / "patches/families.yaml").read_text())["families"]
    known = {row["id"] for row in register}
    for row in bundle["commits"]:
        if row["family"] not in known or not row["paths"]:
            raise ValueError(f"bad member metadata for {row['sha']}")
    diff = subprocess.run(
        ["git", "-C", repo, "diff", "--check", "2b71d22d6a0", head],
        check=False,
        capture_output=True,
        text=True,
    )
    if diff.returncode:
        raise ValueError("base..head diff-check failed:\n" + diff.stdout + diff.stderr)
    if bundle["image"]["id"] != "13a05020f335" or bundle["container"] != {
        "name": "speedy-prod",
        "port": 30000,
    }:
        raise ValueError("runtime identity is not pinned")
    reviews = bundle["reviews"]
    reviewers = {row["reviewer"] for row in reviews}
    exception = bundle.get("review_exception")
    failed_boot_pairs = (
        {"mai-code-2", "hp/qwen4-35b"},
        {"mai-code-2", "mai-code-2-independent"},
    )
    if len(reviews) != 2 or reviewers != REQUIRED_REVIEWERS:
        valid_exception = (
            len(reviews) == 2
            and reviewers in failed_boot_pairs
            and isinstance(exception, dict)
            and exception.get("owner_approved") is True
            and exception.get("reason")
            in {
                "three G1 boot failures; local/qwen3.8 unavailable",
                "four G1 boot failures; local/qwen3.8 unavailable",
                "five G1 boot failures; local/qwen3.8 unavailable",
                "six G1 boot failures; local/qwen3.8 unavailable and HP occupied by test agent",
            }
        )
        if not valid_exception:
            raise ValueError("dual review entries missing")
    if len({row["content_hash"] for row in reviews}) != 1:
        raise ValueError("reviews do not cite one hash")
    if bundle["state"] in {"draft", "reviewed", "cleared"}:
        keys = (
            "commits", "excluded", "families", "kernels", "cpu_gates",
            "engine", "image", "container", "waivers", "metrics", "abba",
        )
        core = {key: bundle[key] for key in keys}
        content_hash = hashlib.sha256(
            yaml.safe_dump(core, sort_keys=True).encode()
        ).hexdigest()
        if bundle["content_hash"] != content_hash:
            raise ValueError(
                f"content hash mismatch: declared={bundle['content_hash']} computed={content_hash}"
            )
    if bundle["state"] in {"cleared", "measured"} and any(
        row["verdict"] != "PASS" for row in reviews
    ):
        raise ValueError("cleared/measured bundle lacks PASS/PASS")
    if bundle["state"] == "draft" and bundle["decision"] != "draft":
        raise ValueError("draft bundle cannot have terminal decision")
    print(
        f"bundle_check=PASS id={bundle['id']} sha={head[:11]} members={len(actual)} "
        f"hash={bundle['content_hash']} state={bundle['state']}"
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    return check(parser.parse_args().manifest)


if __name__ == "__main__":
    raise SystemExit(main())
