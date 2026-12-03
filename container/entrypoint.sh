#!/usr/bin/env bash
# Runtime: engine source is mounted read-only at /opt/sglang and imported via PYTHONPATH.
# Rust extensions must already exist in the tree (container/prebuild.sh); no install at start.
set -euo pipefail
if [[ "${SPEEDY_SKIP_EXT_CHECK:-0}" != 1 ]] && [[ -d /opt/sglang/python/sglang ]]; then
  if ! compgen -G "/opt/sglang/python/sglang/srt/rust_extensions/_*.so" >/dev/null; then
    echo "speedy: rust extensions missing in /opt/sglang; run container/prebuild.sh for this engine tree" >&2
    exit 3
  fi
fi
exec "$@"
