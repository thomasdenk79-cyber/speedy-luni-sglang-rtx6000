#!/usr/bin/env python3
"""Print SGLang runtime dependencies from pyproject.toml, minus packages pinned in lock.txt."""
import re
import sys
import tomllib
from pathlib import Path

PINNED = {"torch", "flashinfer-python", "flashinfer_python", "sglang-kernel", "sglang_kernel", "triton",
          "nvidia-cutlass-dsl", "apache-tvm-ffi", "nixl-cu13", "flashinfer-cubin", "flashinfer-jit-cache"}

deps = tomllib.loads(Path(sys.argv[1]).read_text())["project"]["dependencies"]
for dep in deps:
    name = re.split(r"[\s<>=!~\[;]", dep, maxsplit=1)[0].lower()
    if name not in PINNED and not name.startswith("torch"):
        print(dep)
