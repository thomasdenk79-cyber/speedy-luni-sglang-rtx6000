#!/usr/bin/env python3
"""Overlay the public H4 MTP head onto an FP4-Local checkpoint on CPU.

The FP4-Local base keeps routed MTP experts as per-expert NVFP4 tensors, while
H4 stores each expert's gate/up projection fused as one BF16 tensor. This tool
expands that representation, applies the ModelOpt NVFP4 recipe, writes only
new MTP safetensors shards, and symlinks every unchanged checkpoint entry.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import statistics
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Iterable

# The conversion is intentionally CPU-only, including on GPU hosts.
os.environ["CUDA_VISIBLE_DEVICES"] = ""

import torch
from safetensors import safe_open
from safetensors.torch import save_file


E2M1_LEVELS = torch.tensor(
    [0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0], dtype=torch.float32
)
E2M1_MID = torch.tensor(
    [0.25, 0.75, 1.25, 1.75, 2.5, 3.5, 5.0], dtype=torch.float32
)
E2M1_TIE_UP = torch.tensor([0.75, 1.75, 3.5], dtype=torch.float32)
E4M3_MAX = 448.0
E2M1_MAX = 6.0
BLOCK_SIZE = 16
EXPECTED_EXPERTS = 512
EXPECTED_MTP_TENSORS = 4637
EXPERTS_PER_SHARD = 64


def fail(message: str) -> None:
    raise RuntimeError(message)


def dtype_name(dtype: torch.dtype | str) -> str:
    if isinstance(dtype, str):
        if dtype not in {"BF16", "F8_E4M3", "F32", "U8"}:
            raise RuntimeError(f"unsupported dtype: {dtype}")
        return dtype
    names = {
        torch.bfloat16: "BF16",
        torch.float8_e4m3fn: "F8_E4M3",
        torch.float32: "F32",
        torch.uint8: "U8",
    }
    try:
        return names[dtype]
    except KeyError as exc:
        raise RuntimeError(f"unsupported dtype: {dtype}") from exc


def open_slices(path: Path, keys: Iterable[str]) -> dict[str, tuple[str, list[int]]]:
    result: dict[str, tuple[str, list[int]]] = {}
    with safe_open(path, framework="pt", device="cpu") as shard:
        for key in keys:
            item = shard.get_slice(key)
            result[key] = (dtype_name(item.get_dtype()), list(item.get_shape()))
    return result


def metadata_by_name(
    root: Path, weight_map: dict[str, str]
) -> dict[str, tuple[str, list[int]]]:
    grouped: dict[str, list[str]] = defaultdict(list)
    for name, shard in weight_map.items():
        grouped[shard].append(name)
    result: dict[str, tuple[str, list[int]]] = {}
    for shard, names in sorted(grouped.items()):
        result.update(open_slices(root / shard, names))
    return result


def projection_name(name: str) -> str:
    for projection in ("gate_proj", "up_proj", "down_proj"):
        if f".{projection}." in name:
            return projection
    raise RuntimeError(f"not an expert tensor: {name}")


def old_expert_names(expert: int) -> dict[str, dict[str, str]]:
    prefix = f"mtp.layers.0.mlp.experts.{expert}"
    return {
        projection: {
            "weight": f"{prefix}.{projection}.weight",
            "scale": f"{prefix}.{projection}.weight_scale",
            "global": f"{prefix}.{projection}.weight_scale_2",
        }
        for projection in ("gate_proj", "up_proj", "down_proj")
    }


def build_expected_layout(
    base_meta: dict[str, tuple[str, list[int]]],
    head_meta: dict[str, tuple[str, list[int]]],
) -> tuple[set[str], list[str], dict[str, tuple[str, list[int]]]]:
    gate_fused = head_meta.get("mtp.layers.0.mlp.experts.gate_up_proj")
    down_fused = head_meta.get("mtp.layers.0.mlp.experts.down_proj")
    if gate_fused != ("BF16", [EXPECTED_EXPERTS, 1280, 2560]):
        fail(f"unexpected H4 gate_up_proj metadata: {gate_fused}")
    if down_fused != ("BF16", [EXPECTED_EXPERTS, 2560, 640]):
        fail(f"unexpected H4 down_proj metadata: {down_fused}")

    dense_names = sorted(set(head_meta) - {
        "mtp.layers.0.mlp.experts.gate_up_proj",
        "mtp.layers.0.mlp.experts.down_proj",
    })
    expected_names = set(dense_names)
    generated_meta: dict[str, tuple[str, list[int]]] = {}
    for expert in range(EXPECTED_EXPERTS):
        for projection, names in old_expert_names(expert).items():
            expected_names.update(names.values())
            if projection in ("gate_proj", "up_proj"):
                weight_shape = [640, 1280]
                scale_shape = [640, 160]
            else:
                weight_shape = [2560, 320]
                scale_shape = [2560, 40]
            generated_meta[names["weight"]] = ("U8", weight_shape)
            generated_meta[names["scale"]] = ("F8_E4M3", scale_shape)
            generated_meta[names["global"]] = ("F32", [])

    for name in dense_names:
        if head_meta[name][0] != "BF16":
            fail(f"H4 dense tensor is not BF16: {name}={head_meta[name]}")
        generated_meta[name] = head_meta[name]

    if len(expected_names) != EXPECTED_MTP_TENSORS:
        fail(
            f"H4 expansion produced {len(expected_names)} MTP tensors, "
            f"expected {EXPECTED_MTP_TENSORS}"
        )
    if expected_names != set(base_meta):
        missing = sorted(set(base_meta) - expected_names)
        extra = sorted(expected_names - set(base_meta))
        fail(f"MTP name-set mismatch: missing={extra[:3]} unexpected={missing[:3]}")

    mismatches = []
    for name in sorted(expected_names):
        if generated_meta[name] != base_meta[name]:
            mismatches.append((name, base_meta[name], generated_meta[name]))
    if mismatches:
        name, old, new = mismatches[0]
        fail(
            "FP4-Local dtype/shape parity failed: "
            f"{name}: base={old}, generated={new} ({len(mismatches)} total)"
        )
    return expected_names, dense_names, generated_meta


def round_e2m1(values: torch.Tensor) -> torch.Tensor:
    index = torch.bucketize(values, E2M1_MID, right=False)
    ties_up = torch.zeros_like(values, dtype=torch.bool)
    for boundary in E2M1_TIE_UP:
        ties_up |= values == boundary
    return (index + ties_up).clamp_(0, 7).to(torch.uint8)


def quantize_expert(
    weight: torch.Tensor, weight_scale_2: torch.Tensor | None = None
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    if weight.dtype != torch.bfloat16 or weight.ndim != 2:
        fail(f"expert source must be 2-D BF16, got {weight.dtype} {tuple(weight.shape)}")
    if weight.shape[1] % BLOCK_SIZE:
        fail(f"expert K={weight.shape[1]} is not divisible by {BLOCK_SIZE}")
    source = weight.to(torch.float32).contiguous()
    if not torch.isfinite(source).all():
        fail("expert source contains non-finite values")
    amax = source.abs().amax()
    if not amax.isfinite() or amax <= 0:
        fail(f"invalid expert amax={amax.item()}")

    if weight_scale_2 is None:
        global_scale = (amax / (E4M3_MAX * E2M1_MAX)).reshape(())
    else:
        global_scale = weight_scale_2.to(torch.float32).reshape(()).clone()
        if not global_scale.isfinite() or global_scale <= 0:
            fail(f"invalid supplied global scale={global_scale.item()}")
    encode_scale = 1.0 / global_scale
    rows, columns = source.shape
    blocks = source.reshape(rows, columns // BLOCK_SIZE, BLOCK_SIZE)
    block_amax = blocks.abs().amax(dim=-1)
    scale_real = (block_amax / E2M1_MAX * encode_scale).clamp_(0.0, E4M3_MAX)
    block_scale = scale_real.to(torch.float8_e4m3fn).contiguous()
    effective = (block_scale.to(torch.float32) / encode_scale).unsqueeze(-1)
    normalized = torch.where(
        effective > 0,
        blocks / effective.clamp_min(1e-38),
        torch.zeros_like(blocks),
    )
    codes = round_e2m1(normalized.abs()) | (normalized < 0).to(torch.uint8) * 8
    codes = codes.reshape(rows, columns)
    packed = codes[:, 0::2] | (codes[:, 1::2] << 4)
    return packed.contiguous(), block_scale, global_scale.to(torch.float32)


def dequantize_expert(
    packed: torch.Tensor, block_scale: torch.Tensor, global_scale: torch.Tensor
) -> torch.Tensor:
    rows, half_columns = packed.shape
    codes = torch.empty((rows, half_columns * 2), dtype=torch.uint8)
    codes[:, 0::2] = packed & 0x0F
    codes[:, 1::2] = packed >> 4
    values = torch.where(
        (codes & 0x08) > 0,
        -E2M1_LEVELS[(codes & 0x07).to(torch.int64)],
        E2M1_LEVELS[(codes & 0x07).to(torch.int64)],
    )
    effective = block_scale.to(torch.float32) * global_scale
    return values * effective.repeat_interleave(BLOCK_SIZE, dim=1)


def relative_error(reference: torch.Tensor, reconstructed: torch.Tensor) -> float:
    ref = reference.to(torch.float32)
    result = torch.linalg.vector_norm(reconstructed - ref) / torch.linalg.vector_norm(ref)
    return float(result)


def percentile_summary(values: list[float]) -> dict[str, float]:
    if not values:
        return {}
    ordered = sorted(values)
    return {
        "min": ordered[0],
        "p01": ordered[math.ceil(0.01 * len(ordered)) - 1],
        "p50": ordered[math.ceil(0.50 * len(ordered)) - 1],
        "p99": ordered[math.ceil(0.99 * len(ordered)) - 1],
        "max": ordered[-1],
    }


def byte_hist_summary(histogram: torch.Tensor) -> dict[str, float]:
    value_hist: list[tuple[float, int]] = []
    bytes_tensor = torch.arange(256, dtype=torch.uint8).view(torch.float8_e4m3fn)
    decoded = bytes_tensor.to(torch.float32)
    for index, count in enumerate(histogram.tolist()):
        if count:
            value_hist.append((float(decoded[index]), count))
    value_hist.sort(key=lambda item: item[0])
    total = sum(count for _, count in value_hist)
    result = {
        "min": value_hist[0][0],
        "max": value_hist[-1][0],
    }
    for label, quantile in (("p01", 0.01), ("p50", 0.50), ("p99", 0.99)):
        target = math.ceil(quantile * total)
        seen = 0
        for value, count in value_hist:
            seen += count
            if seen >= target:
                result[label] = value
                break
    return result


def read_old_scale_histograms(
    root: Path,
    weight_map: dict[str, str],
    base_meta: dict[str, tuple[str, list[int]]],
) -> tuple[dict[str, list[float]], dict[str, torch.Tensor]]:
    globals_by_projection: dict[str, list[float]] = defaultdict(list)
    histograms = {
        projection: torch.zeros(256, dtype=torch.int64)
        for projection in ("gate_proj", "up_proj", "down_proj", "all")
    }
    by_shard: dict[str, list[str]] = defaultdict(list)
    for name in base_meta:
        if name.endswith(".weight_scale") or name.endswith(".weight_scale_2"):
            by_shard[weight_map[name]].append(name)
    for shard, names in sorted(by_shard.items()):
        with safe_open(root / shard, framework="pt", device="cpu") as source:
            for name in names:
                tensor = source.get_tensor(name)
                projection = projection_name(name)
                if name.endswith(".weight_scale_2"):
                    globals_by_projection[projection].append(float(tensor.item()))
                else:
                    counts = torch.bincount(
                        tensor.view(torch.uint8).reshape(-1).to(torch.int64),
                        minlength=256,
                    )
                    histograms[projection] += counts
                    histograms["all"] += counts
    globals_by_projection["all"] = [
        value for projection in ("gate_proj", "up_proj", "down_proj")
        for value in globals_by_projection[projection]
    ]
    return globals_by_projection, histograms


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(8 << 20):
            digest.update(block)
    return digest.hexdigest()


def verify_output(
    out: Path,
    expected_names: set[str],
    expected_meta: dict[str, tuple[str, list[int]]],
) -> None:
    index = json.loads((out / "model.safetensors.index.json").read_text())
    output_names = {name for name in index["weight_map"] if name.startswith("mtp.")}
    if output_names != expected_names:
        fail(f"output index has {len(output_names)} MTP names, expected {len(expected_names)}")
    actual_meta = metadata_by_name(
        out, {name: index["weight_map"][name] for name in expected_names}
    )
    mismatches = [
        (name, expected_meta[name], actual_meta.get(name))
        for name in sorted(expected_names)
        if actual_meta.get(name) != expected_meta[name]
    ]
    if mismatches:
        fail(f"output tensor parity failed: {mismatches[:2]}")


def convert(base: Path, head_path: Path, out: Path) -> dict[str, object]:
    base = base.resolve()
    head_path = head_path.resolve()
    out = out.absolute()
    if os.path.lexists(out):
        fail(f"refused: output already exists: {out}")
    if not base.is_dir() or not (base / "model.safetensors.index.json").is_file():
        fail(f"base is not a sharded checkpoint: {base}")
    if not head_path.is_file():
        fail(f"H4 head is not a file: {head_path}")
    if torch.cuda.is_available():
        fail("CUDA became available; refusing non-CPU conversion")

    base_index = json.loads((base / "model.safetensors.index.json").read_text())
    base_weight_map = base_index["weight_map"]
    base_mtp = {name: shard for name, shard in base_weight_map.items() if name.startswith("mtp.")}
    if len(base_mtp) != EXPECTED_MTP_TENSORS:
        fail(f"base has {len(base_mtp)} MTP tensors, expected {EXPECTED_MTP_TENSORS}")
    base_meta = metadata_by_name(base, base_mtp)
    with safe_open(head_path, framework="pt", device="cpu") as head:
        head_meta = {
            name: (
                dtype_name(head.get_slice(name).get_dtype()),
                list(head.get_slice(name).get_shape()),
            )
            for name in head.keys()
        }
    if len(head_meta) != 31 or any(not name.startswith("mtp.") for name in head_meta):
        fail(f"expected exactly 31 MTP tensors in H4 head, got {len(head_meta)}")
    expected_names, dense_names, expected_meta = build_expected_layout(base_meta, head_meta)

    old_globals, old_histograms = read_old_scale_histograms(base, base_mtp, base_meta)
    projections = ("gate_proj", "up_proj", "down_proj")
    if not all(len(old_globals[p]) == EXPECTED_EXPERTS for p in projections):
        fail("base did not yield one old global scale per expert/projection")

    out.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=f".{out.name}.part-", dir=out.parent))
    errors: dict[str, list[float]] = defaultdict(list)
    new_globals: dict[str, list[float]] = defaultdict(list)
    new_histograms = {
        projection: torch.zeros(256, dtype=torch.int64)
        for projection in ("gate_proj", "up_proj", "down_proj", "all")
    }
    rewritten_map = dict(base_weight_map)
    new_shards: list[Path] = []

    try:
        with safe_open(head_path, framework="pt", device="cpu") as head:
            dense_tensors: dict[str, torch.Tensor] = {}
            for name in dense_names:
                dense_tensors[name] = head.get_tensor(name).contiguous()
            dense_shard = temporary / "h4-mtp-dense.safetensors"
            save_file(dense_tensors, dense_shard, metadata={"format": "pt", "source": "H4"})
            new_shards.append(dense_shard)
            for name in dense_names:
                rewritten_map[name] = dense_shard.name

            gate_up_slice = head.get_slice("mtp.layers.0.mlp.experts.gate_up_proj")
            down_slice = head.get_slice("mtp.layers.0.mlp.experts.down_proj")
            for expert_start in range(0, EXPECTED_EXPERTS, EXPERTS_PER_SHARD):
                tensors: dict[str, torch.Tensor] = {}
                expert_stop = min(expert_start + EXPERTS_PER_SHARD, EXPECTED_EXPERTS)
                for expert in range(expert_start, expert_stop):
                    gate_up = gate_up_slice[expert : expert + 1].squeeze(0).contiguous()
                    gate, up = gate_up.chunk(2, dim=-2)
                    down = down_slice[expert : expert + 1].squeeze(0).contiguous()
                    # FP4-Local's two w13 shards share one global scale, as shown
                    # by every old gate/up weight_scale_2 pair being identical.
                    # This is also the scale ModelOpt derives for fused gate_up.
                    gate_up_scale_2 = (
                        gate_up.to(torch.float32).abs().amax()
                        / (E4M3_MAX * E2M1_MAX)
                    )
                    sources = {"gate_proj": gate, "up_proj": up, "down_proj": down}
                    names = old_expert_names(expert)
                    for projection, source_weight in sources.items():
                        supplied_scale = (
                            gate_up_scale_2 if projection in ("gate_proj", "up_proj") else None
                        )
                        packed, block_scale, global_scale = quantize_expert(
                            source_weight, supplied_scale
                        )
                        tensors[names[projection]["weight"]] = packed
                        tensors[names[projection]["scale"]] = block_scale
                        tensors[names[projection]["global"]] = global_scale
                        reconstructed = dequantize_expert(packed, block_scale, global_scale)
                        errors[projection].append(relative_error(source_weight, reconstructed))
                        new_globals[projection].append(float(global_scale.item()))
                        counts = torch.bincount(
                            block_scale.view(torch.uint8).reshape(-1).to(torch.int64),
                            minlength=256,
                        )
                        new_histograms[projection] += counts
                        new_histograms["all"] += counts

                shard_name = f"h4-mtp-experts-{expert_start:03d}-{expert_stop - 1:03d}.safetensors"
                shard_path = temporary / shard_name
                save_file(tensors, shard_path, metadata={"format": "pt", "source": "H4-NVFP4"})
                new_shards.append(shard_path)
                for name in tensors:
                    rewritten_map[name] = shard_name
                print(f"wrote {shard_name}: experts {expert_start}..{expert_stop - 1}", flush=True)

        for name in sorted(base.iterdir(), key=lambda item: item.name):
            if name.name == "model.safetensors.index.json":
                continue
            os.symlink(name, temporary / name.name)
        new_index = dict(base_index)
        new_index["weight_map"] = rewritten_map
        (temporary / "model.safetensors.index.json").write_text(
            json.dumps(new_index, indent=2) + "\n"
        )
        verify_output(temporary, expected_names, expected_meta)

        for projection in ("gate_proj", "up_proj", "down_proj"):
            if len(errors[projection]) != EXPECTED_EXPERTS:
                fail(f"error accounting mismatch for {projection}")
            if len(new_globals[projection]) != EXPECTED_EXPERTS:
                fail(f"global-scale accounting mismatch for {projection}")
        errors["all"] = [
            value for projection in ("gate_proj", "up_proj", "down_proj")
            for value in errors[projection]
        ]
        new_globals["all"] = [
            value for projection in ("gate_proj", "up_proj", "down_proj")
            for value in new_globals[projection]
        ]

        report: dict[str, object] = {
            "base": str(base),
            "head": str(head_path),
            "out": str(out),
            "name_dtype_shape_parity": {
                "matched": len(expected_names),
                "expected": EXPECTED_MTP_TENSORS,
            },
            "relative_error": {
                projection: {
                    "tensors": len(values),
                    "median": statistics.median(values),
                    "max": max(values),
                }
                for projection, values in errors.items()
            },
            "weight_scale_2": {
                "old": {
                    p: percentile_summary(old_globals[p])
                    for p in (*projections, "all")
                },
                "new": {
                    p: percentile_summary(new_globals[p])
                    for p in (*projections, "all")
                },
            },
            "block_scale": {
                "old": {
                    p: byte_hist_summary(old_histograms[p])
                    for p in (*projections, "all")
                },
                "new": {
                    p: byte_hist_summary(new_histograms[p])
                    for p in (*projections, "all")
                },
            },
            "new_shards": [],
        }
        for shard in new_shards:
            report["new_shards"].append(
                {
                    "name": shard.name,
                    "bytes": shard.stat().st_size,
                    "sha256": sha256_file(shard),
                }
            )
        os.rename(temporary, out)
        report["out"] = str(out)
        return report
    except BaseException:
        shutil.rmtree(temporary, ignore_errors=True)
        raise


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", required=True, type=Path)
    parser.add_argument("--head", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        report = convert(args.base, args.head, args.out)
    except Exception as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
