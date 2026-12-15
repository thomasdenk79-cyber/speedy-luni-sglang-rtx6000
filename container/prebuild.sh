#!/usr/bin/env bash
# Per engine tree: build Rust extensions in place (tree mounted rw), once per engine SHA.
# Usage: container/prebuild.sh <engine-tree> [image]
set -euo pipefail
tree=$(cd "${1:?engine tree}" && pwd)
image=${2:-localhost/speedy-sglang-base:latest}
sha=$(git -C "$tree" rev-parse --short=12 HEAD)
cache=/srv/llm-cache/speedy/$sha
mkdir -p "$cache/cargo-target"
podman run --rm --security-opt label=disable \
  -e SPEEDY_SKIP_EXT_CHECK=1 -e CARGO_TARGET_DIR=/cache/cargo-target -e SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0+speedy.$sha \
  -v "$tree:/opt/sglang:rw" -v "$cache:/cache:rw" "$image" \
  bash -c 'apt-get update -qq && apt-get install -y -qq cmake nasm >/dev/null && cd /opt/sglang/python && python setup.py build_rust --inplace --release'
# cmake+nasm are build-time-only deps (turbojpeg-sys needs cmake; nasm keeps SIMD on);
# they go into the ephemeral container, NOT the verified image - identity untouched.
ls "$tree"/python/sglang/srt/rust_extensions/_*.so
