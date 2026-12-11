#!/usr/bin/env python3
"""Validate a completed Hugging Face donor snapshot without network access."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path

GIT_OID_RE = re.compile(r"[0-9a-f]{40}")
REVISION_RE = GIT_OID_RE
SHA256_RE = re.compile(r"[0-9a-f]{64}")


def canonical_manifest(revision: str, rows: list[dict]) -> tuple[bytes, str]:
    payload = {
        "bytes": sum(row["size"] for row in rows),
        "file_count": len(rows),
        "files": rows,
        "revision": revision,
        "schema": 1,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return encoded, hashlib.sha256(encoded).hexdigest()


def file_hashes(path: Path) -> tuple[str, str, int]:
    """Return raw SHA-256, Git blob OID and size from one stable open file."""
    sha256 = hashlib.sha256()
    git_blob = hashlib.sha1()
    with path.open("rb") as source:
        before = os.fstat(source.fileno())
        git_blob.update(f"blob {before.st_size}\0".encode())
        for chunk in iter(lambda: source.read(8 << 20), b""):
            sha256.update(chunk)
            git_blob.update(chunk)
        after = os.fstat(source.fileno())
        path_stat = path.lstat()
        identity = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
        if identity != (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
        ) or identity != (
            path_stat.st_dev,
            path_stat.st_ino,
            path_stat.st_size,
            path_stat.st_mtime_ns,
        ):
            raise OSError(f"file changed while hashing: {path}")
    return sha256.hexdigest(), git_blob.hexdigest(), before.st_size


def verify(
    model: Path,
    revision: str,
    expected_count: int,
    expected_bytes: int,
    expected_manifest_sha256: str,
    output: Path,
) -> dict:
    if not model.is_dir():
        raise ValueError(f"donor model is not a directory: {model}")
    if not REVISION_RE.fullmatch(revision):
        raise ValueError(f"invalid expected revision: {revision}")
    if not SHA256_RE.fullmatch(expected_manifest_sha256):
        raise ValueError("invalid expected manifest SHA-256")

    broken = sorted(str(path.relative_to(model)) for path in model.rglob("*") if path.is_symlink() and not path.exists())
    if broken:
        raise ValueError(f"broken symlinks: {', '.join(broken)}")

    cache = model / ".cache" / "huggingface" / "download"
    if cache.is_symlink() or (model / ".cache").is_symlink() or (model / ".cache/huggingface").is_symlink():
        raise ValueError("Hugging Face cache path must not be a symlink")
    metadata = sorted(cache.glob("*.metadata"))
    if len(metadata) != expected_count:
        raise ValueError(f"metadata file count {len(metadata)} != {expected_count}")

    rows: list[dict] = []
    expected_names: set[str] = set()
    for path in metadata:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"metadata is not a regular file: {path.name}")
        lines = path.read_text(encoding="utf-8").splitlines()
        if len(lines) != 3:
            raise ValueError(f"malformed metadata: {path.name}")
        actual_revision, expected_hash, timestamp = (line.strip() for line in lines)
        if actual_revision != revision:
            raise ValueError(f"revision mismatch in {path.name}: {actual_revision}")
        is_git_blob = bool(GIT_OID_RE.fullmatch(expected_hash))
        is_sha256 = bool(SHA256_RE.fullmatch(expected_hash))
        if not is_git_blob and not is_sha256:
            raise ValueError(f"invalid ETag in {path.name}")
        try:
            float(timestamp)
        except ValueError as exc:
            raise ValueError(f"invalid timestamp in {path.name}") from exc

        name = path.name[: -len(".metadata")]
        if not name or name in expected_names or Path(name).name != name:
            raise ValueError(f"invalid or duplicate model file name: {name!r}")
        expected_names.add(name)
        final = model / name
        if final.is_symlink() or not final.is_file():
            raise ValueError(f"model file is missing or not regular: {name}")
        actual_sha256, actual_git_blob, actual_size = file_hashes(final)
        observed = actual_git_blob if is_git_blob else actual_sha256
        if observed != expected_hash:
            raise ValueError(f"etag mismatch for {name}")
        rows.append({"path": name, "sha256": actual_sha256, "size": actual_size})

    actual_names = {
        path.name for path in model.iterdir() if path.is_file() or path.is_symlink()
    }
    extra = sorted(actual_names - expected_names)
    missing = sorted(expected_names - actual_names)
    if extra or missing:
        raise ValueError(f"top-level file set mismatch: extra={extra} missing={missing}")

    rows.sort(key=lambda row: row["path"])
    encoded, manifest_sha256 = canonical_manifest(revision, rows)
    if sum(row["size"] for row in rows) != expected_bytes:
        raise ValueError("donor model byte count mismatch")
    if manifest_sha256 != expected_manifest_sha256:
        raise ValueError(
            f"donor checkpoint manifest SHA-256 mismatch: {manifest_sha256}"
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.name + f".tmp.{os.getpid()}")
    temporary.write_bytes(encoded + b"\n")
    temporary.replace(output)
    return {
        "bytes": expected_bytes,
        "file_count": expected_count,
        "manifest_sha256": manifest_sha256,
        "output": str(output),
        "revision": revision,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--expected-count", type=int, required=True)
    parser.add_argument("--expected-bytes", type=int, required=True)
    parser.add_argument("--expected-manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = verify(
            args.model,
            args.revision,
            args.expected_count,
            args.expected_bytes,
            args.expected_manifest_sha256,
            args.output,
        )
    except (OSError, UnicodeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
