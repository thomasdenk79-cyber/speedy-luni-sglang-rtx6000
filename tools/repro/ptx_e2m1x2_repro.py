#!/usr/bin/env python3
"""Compile and numerically check SGLang's native e2m1x2 PTX unpack on SM120."""

import argparse
import os

import torch
import triton
import triton.language as tl
from triton.backends.compiler import GPUTarget
from triton.compiler import ASTSource, compile as triton_compile

from sglang.srt.layers.quantization.w4a16_nvfp4_gemv import (
    _unpack_dequant,
    _unpack_dequant_ptx,
)


@triton.jit
def _unpack_repro_kernel(
    packed_ptr,
    output_ptr,
    ROWS: tl.constexpr,
    PACKED_K: tl.constexpr,
    USE_PTX: tl.constexpr,
):
    row = tl.arange(0, ROWS)[:, None]
    packed_k = tl.arange(0, PACKED_K)[None, :]
    packed = tl.load(packed_ptr + row * PACKED_K + packed_k)
    if USE_PTX:
        values = _unpack_dequant_ptx(packed, ROWS, PACKED_K)
    else:
        values = _unpack_dequant(packed, ROWS, PACKED_K)
    output_k = tl.arange(0, 2 * PACKED_K)[None, :]
    tl.store(output_ptr + row * (2 * PACKED_K) + output_k, values)


def compile_only() -> int:
    """Compile for SM120 without initializing CUDA, for ptxas-only diagnosis."""
    rows = 4
    packed_k = 8
    source = ASTSource(
        _unpack_repro_kernel,
        signature={"packed_ptr": "*u8", "output_ptr": "*bf16"},
        constexprs={"ROWS": rows, "PACKED_K": packed_k, "USE_PTX": True},
    )
    compiled = triton_compile(
        source,
        target=GPUTarget(backend="cuda", arch=120, warp_size=32),
        options={"num_warps": 1, "num_stages": 1},
    )
    ptx = compiled.asm["ptx"]
    target_lines = [line for line in ptx.splitlines() if line.lstrip().startswith(".target")]
    print(f"torch={torch.__version__} cuda={torch.version.cuda} triton={triton.__version__}")
    print(f"TRITON_PTXAS_PATH={os.environ.get('TRITON_PTXAS_PATH', '<default>')}")
    print(
        "TRITON_PTXAS_BLACKWELL_PATH="
        + os.environ.get("TRITON_PTXAS_BLACKWELL_PATH", "<default>")
    )
    print(f"resolved_blackwell_ptxas={triton.knobs.nvidia.ptxas_blackwell.path}")
    print("COMPILED: " + (target_lines[0].strip() if target_lines else "target=<missing>"))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--compile-only",
        action="store_true",
        help="compile for SM120 without CUDA initialization or numerical launch",
    )
    args = parser.parse_args()
    if args.compile_only:
        return compile_only()
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable")
    capability = torch.cuda.get_device_capability()
    if capability[0] != 12:
        raise RuntimeError(f"expected SM120, got compute capability {capability}")

    rows = 4
    packed_k = 8
    generator = torch.Generator(device="cuda").manual_seed(20261205)
    packed = torch.randint(
        0, 256, (rows, packed_k), dtype=torch.uint8, device="cuda", generator=generator
    )
    ptx = torch.empty((rows, packed_k * 2), dtype=torch.bfloat16, device="cuda")
    software = torch.empty_like(ptx)

    print(f"torch={torch.__version__} cuda={torch.version.cuda} triton={triton.__version__}")
    print(f"gpu={torch.cuda.get_device_name()} capability={capability}")
    print(f"TRITON_PTXAS_PATH={os.environ.get('TRITON_PTXAS_PATH', '<default>')}")
    print(
        "TRITON_PTXAS_BLACKWELL_PATH="
        + os.environ.get("TRITON_PTXAS_BLACKWELL_PATH", "<default>")
    )
    print(f"resolved_blackwell_ptxas={triton.knobs.nvidia.ptxas_blackwell.path}")

    _unpack_repro_kernel[(1,)](
        packed, software, ROWS=rows, PACKED_K=packed_k, USE_PTX=False, num_warps=1
    )
    # The portable bit trick intentionally carries 2^-14. The native instruction
    # returns the actual e2m1 values, so normalize the portable output for comparison.
    software.mul_(16384.0)
    _unpack_repro_kernel[(1,)](
        packed, ptx, ROWS=rows, PACKED_K=packed_k, USE_PTX=True, num_warps=1
    )
    torch.cuda.synchronize()

    diff = (ptx.float() - software.float()).abs()
    max_abs_diff = diff.max().item()
    bitwise = torch.equal(ptx.view(torch.int16), software.view(torch.int16))
    verdict = "MATCH" if bitwise and max_abs_diff == 0.0 else "MISMATCH"
    print(f"{verdict}: max_abs_diff={max_abs_diff:.9g} bitwise={bitwise}")
    return 0 if verdict == "MATCH" else 1


if __name__ == "__main__":
    raise SystemExit(main())
