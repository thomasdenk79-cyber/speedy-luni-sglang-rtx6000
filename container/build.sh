#!/usr/bin/env bash
set -euo pipefail
ENGINE_SHA=$(git -C /srv/community-repos/speedy-wt/next rev-parse HEAD)
LOCK_SHA=$(sha256sum "$(dirname "$0")/lock.txt" | cut -d' ' -f1)
TAG="localhost/speedy-sglang:${ENGINE_SHA:0:12}-${LOCK_SHA:0:8}"
MAX_JOBS=8 FLASHINFER_NINJA_JOBS=8 CMAKE_BUILD_PARALLEL_LEVEL=8 podman build --squash \
  --tag "$TAG" --build-arg BASE=docker.io/nvidia/cuda:13.0.2-devel-ubuntu24.04 -f "$(dirname "$0")/Containerfile" "$(dirname "$0")"
printf '%s\n' "$TAG"
