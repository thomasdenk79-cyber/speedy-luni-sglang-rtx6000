#!/usr/bin/env python3
"""Print SGLang runtime dependencies from pyproject.toml, minus packages pinned in lock.txt."""
import re
import sys
import tomllib
from pathlib import Path

PINNED = {"torch", "flashinfer-python", "flashinfer_python", "sglang-kernel", "sglang_kernel", "triton",
          "nvidia-cutlass-dsl", "apache-tvm-ffi", "nixl-cu13", "flashinfer-cubin", "flashinfer-jit-cache"}

# Excluded: no released version satisfies the lock's torch==2.13.0+cu130 (PyPI proof
# 2026-12-15: sgl-fa3 all torch==2.14.1/2.15.0; sgl-flash-mla all torch>=2.14.1;
# sgl-deep-ep 0.1.3.* torch==2.15.0). Original verified image never contained them.
# Runtime proof unused on target config: fa3 import SM90-only + ImportError-guarded
# (host is SM120); flash_mla imports live in SAIL/NPU/DeepSeek-v4-mega backends
# (model qwen4_exp, backend CUDA); deep_ep only in DeepEP token dispatchers (TP1, no EP).
EXCLUDED = {"sgl-fa3", "sgl-flash-mla", "sgl-deep-ep"}

deps = tomllib.loads(Path(sys.argv[1]).read_text())["project"]["dependencies"]
for dep in deps:
    name = re.split(r"[\s<>=!~\[;]", dep, maxsplit=1)[0].lower()
    if name not in PINNED and name not in EXCLUDED and not name.startswith("torch"):
        print(dep)
