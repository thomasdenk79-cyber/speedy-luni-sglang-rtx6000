#!/usr/bin/env bash
set -euo pipefail
if [[ -d /opt/sglang/python && -f /opt/sglang/python/pyproject.toml ]]; then
  uv pip install --python /opt/speedy/venv/bin/python --no-deps -e /opt/sglang/python
fi
exec "$@"
