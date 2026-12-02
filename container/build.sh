#!/usr/bin/env bash
# Build the base image for the current lock. Engine code is not baked in (mounted at run time).
# Usage: container/build.sh [engine-tree]   (engine tree only supplies the dependency list)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
engine=${1:-/srv/community-repos/speedy-wt/next}
python3 "$here/engine-deps.py" "$engine/python/pyproject.toml" > "$here/engine-deps.txt"
lock_sha=$(cat "$here/lock.txt" "$here/engine-deps.txt" "$here/Containerfile" | sha256sum | cut -c1-8)
tag="localhost/speedy-sglang-base:$lock_sha"
base=$(sed -n 's/^base=//p' "$here/lock.txt")
rust=$(sed -n 's/^rust=//p' "$here/lock.txt")
podman build --tag "$tag" --build-arg BASE="$base" --build-arg RUST="$rust" -f "$here/Containerfile" "$here" >&2
podman tag "$tag" localhost/speedy-sglang-base:latest
echo "$tag"
