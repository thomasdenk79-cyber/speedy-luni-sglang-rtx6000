#!/usr/bin/env python3
"""Fail-closed GPU-kernel inventory comparison for torch-profiler traces.

Kernel specializations may legitimately change their generated name, but only
through the explicit scoped families in ``norm``.  A release comparison also
requires paired identity manifests so a partial or unrelated trace cannot
self-qualify.
"""

import argparse
import glob
import gzip
import hashlib
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

_DURATION = re.compile(r"/(?:u2/)?([0-9a-f]{7,40})(?:/|$)")
_STEP_NAME = re.compile(r"^_qsa_draft_(?:steps|graph)_metadata_kernel$")
_WAIVER = re.compile(r"^KERNEL\s+(\S+)\s+(\S+:\d+(?:,\S+:\d+)*)\s+(.+)$")
_REPLACE = re.compile(
    r"^REPLACE\s+(.+?)\s+->\s+(.+?)\s+"
    r"(\S+:\d+(?:,\S+:\d+)*)\s+(.+)$"
)
_GROUP_SEP = "@@"
_REPOSITORY = Path(__file__).resolve().parents[1]
_SCOPED_FAMILIES = (
    "cutlass:",
    "sglang:act_and_mul_silu_bf16",
    "trtllm:moe_do_activation_nvfp4_silu_bf16",
    "sglang:qsa_index_q_prep_bf16_128",
    "sglang:qsa_index_k_compress_bf16_128",
)


class Inventory(dict):
    """Kernel totals plus trace provenance used by the fail-closed gate."""

    def __init__(self, *args, path="", **kwargs):
        super().__init__(*args, **kwargs)
        self.path = path
        self.collisions = {}
        self.metadata = {}


def norm(name: str) -> str:
    """Normalize only explicitly reviewed generated-name families."""
    value = name.replace("void ", "").strip()
    if re.fullmatch(r"kernel_cake_qsa_nvfp4_[0-9a-f]{16,32}", value):
        return "kernel_cake_qsa_nvfp4"
    if value.startswith("_ZN") and "DeviceGemmMxfp8GemmSm120" in value:
        return "cutlass:mxfp8-gemm-sm120"
    if (
        value.startswith("_ZN")
        and "GemmUniversal" in value
        and "GroupProblemShape" in value
    ):
        return "cutlass:grouped-gemm-universal"
    if re.fullmatch(
        r"sglang::act_and_mul_kernel<__nv_bfloat16, \(sglang::ActivationKind\)0, "
        r"(?:true|false)(?:, (?:true|false)){3,6}>\(sglang::ActivationParams\)",
        value,
    ):
        return "sglang:act_and_mul_silu_bf16"
    if re.fullmatch(
        r"tensorrt_llm::kernels::cutlass_kernels::doActivationKernel<"
        r"__nv_fp4_e2m1, __nv_bfloat16, __nv_bfloat16, "
        r"tensorrt_llm::kernels::cutlass_kernels::GLUAdaptor<cutlass::epilogue::thread::SiLu>, "
        r"\(tensorrt_llm::kernels::cutlass_kernels::TmaWarpSpecializedGroupedGemmInput::FpXBlockScalingType\)1, "
        r"false, std::integral_constant<bool, false>\s*>\([^)]+\)",
        value,
    ):
        return "trtllm:moe_do_activation_nvfp4_silu_bf16"
    if re.fullmatch(
        r"sglang::qsa_index_q_prep_kernel<__nv_bfloat16, (?:__nv_bfloat16, )?128, "
        r"true, true>\(sglang::QsaIndexQPrepParams\)",
        value,
    ):
        return "sglang:qsa_index_q_prep_bf16_128"
    if re.fullmatch(
        r"sglang::qsa_index_k_compress_kernel<__nv_bfloat16, (?:__nv_bfloat16, )?128, "
        r"true, true>\(sglang::QsaIndexKCompressParams\)",
        value,
    ):
        return "sglang:qsa_index_k_compress_bf16_128"
    if value.startswith("at::native::vectorized_elementwise_kernel<"):
        value = re.sub(
            r"(std::array<char\*, \d+ul>)(?:, false|\s*)>\(",
            r"\1>(",
            value,
        )
    return value


def resolve(path: str) -> str:
    candidate = Path(path)
    if candidate.is_file():
        return str(candidate)
    matches = sorted(glob.glob(str(candidate / "*.json.gz")))
    if len(matches) != 1:
        raise ValueError(f"expected one trace under {path}, found {len(matches)}")
    return matches[0]


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _finite(value) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def load(path: str) -> Inventory:
    trace_path = resolve(path)
    try:
        with gzip.open(trace_path, "rt", encoding="utf-8") as stream:
            payload = json.load(stream)
    except (OSError, EOFError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read profiler trace {trace_path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"trace {trace_path} is not a JSON object")
    events = payload.get("traceEvents")
    if not isinstance(events, list):
        raise ValueError(f"trace {trace_path} has no traceEvents list")

    timed = []
    completed = 0
    marker_spans = []
    for index, event in enumerate(events):
        if not isinstance(event, dict):
            raise ValueError(f"trace {trace_path} event {index} is not an object")
        if event.get("ph") != "X":
            continue
        completed += 1
        ts = event.get("ts", 0)
        duration = event.get("dur")
        if not _finite(ts) or not _finite(duration) or duration < 0:
            raise ValueError(f"trace {trace_path} has malformed event {index} timing")
        event_end = float(ts) + float(duration)
        if not math.isfinite(event_end):
            raise ValueError(f"trace {trace_path} event {index} timing overflows")
        row = (float(ts), event_end, event)
        timed.append(row)
        if (
            event.get("cat") == "kernel"
            and isinstance(event.get("name"), str)
            and _STEP_NAME.fullmatch(event["name"])
        ):
            marker_spans.append(row[:2])

    if marker_spans:
        marker_starts = sorted(start for start, _end in marker_spans)
        window_start = marker_starts[0]
        if len(marker_starts) > 1:
            # Include normal scheduler variation in the final interval, but do
            # not let one profiler pause pull teardown work into the window.
            cadences = sorted(
                right - left for left, right in zip(marker_starts, marker_starts[1:])
            )
            cadence = cadences[math.ceil(0.9 * len(cadences)) - 1]
            window_end = marker_starts[-1] + cadence
        else:
            window_end = marker_spans[-1][1]
        measured = [
            row
            for row in timed
            if row[0] < window_end and row[1] > window_start
        ]
    else:
        window_start = min((row[0] for row in timed), default=0.0)
        window_end = max((row[1] for row in timed), default=0.0)
        measured = timed

    aggregate = defaultdict(lambda: [0, 0.0])
    raw_names = defaultdict(set)
    total_busy = 0.0
    kernel_steps = len(marker_spans)
    for ts, event_end, event in measured:
        name = event.get("name")
        if event.get("cat") != "kernel":
            continue
        if not isinstance(name, str) or not name:
            raise ValueError(f"trace {trace_path} has a malformed kernel event")
        key = norm(name)
        if not key:
            raise ValueError(f"trace {trace_path} kernel normalizes to an empty name")
        raw_names[key].add(name)
        row = aggregate[key]
        duration = event_end - ts
        total = row[1] + duration
        if not math.isfinite(total):
            raise ValueError(f"trace {trace_path} kernel busy time overflows")
        global_total = total_busy + duration
        if not math.isfinite(global_total):
            raise ValueError(f"trace {trace_path} global kernel busy time overflows")
        total_busy = global_total
        row[0] += 1
        row[1] = total

    if not completed or not aggregate:
        raise ValueError(
            f"trace {trace_path} has {completed} completed events and "
            f"{sum(value[0] for value in aggregate.values())} kernel calls"
        )
    inventory = Inventory(dict(aggregate), path=trace_path)
    inventory.collisions = {
        key: sorted(names) for key, names in raw_names.items() if len(names) > 1
    }
    inventory.metadata = {
        "trace_sha256": _sha256(trace_path),
        "steps": kernel_steps,
        "span_us": 0.0 if not timed else window_end - window_start,
        "device": payload.get("deviceProperties"),
        "record_shapes": payload.get("record_shapes"),
        "trace_name": payload.get("traceName"),
    }
    return inventory


def _identity_path(trace_path: str, explicit: str = "") -> Path:
    adjacent = Path(trace_path + ".identity.json")
    if explicit and Path(explicit).resolve() != adjacent.resolve():
        raise ValueError(
            f"identity manifest must be adjacent to trace: expected {adjacent}"
        )
    return adjacent


def load_identity(trace: Inventory, explicit: str = "") -> dict:
    path = _identity_path(trace.path, explicit)
    try:
        payload = json.loads(path.read_text())
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read identity manifest {path}: {exc}") from exc
    required = {
        "trace_sha256",
        "sha",
        "phase",
        "steps",
        "execution",
        "shapes",
        "work",
        "routes",
    }
    if not isinstance(payload, dict) or not required <= payload.keys():
        missing = (
            sorted(required - payload.keys())
            if isinstance(payload, dict)
            else sorted(required)
        )
        raise ValueError(f"identity manifest {path} missing fields: {missing}")
    for field in ("trace_sha256", "sha", "phase", "execution", "shapes", "work"):
        if not isinstance(payload[field], str) or not payload[field].strip():
            raise ValueError(f"identity manifest {path} field {field} must be text")
    if not re.fullmatch(r"[0-9a-f]{64}", payload["trace_sha256"]):
        raise ValueError(f"identity manifest {path} has an invalid trace hash")
    if not re.fullmatch(r"[0-9a-f]{7,40}", payload["sha"]):
        raise ValueError(f"identity manifest {path} has an invalid engine SHA")
    if payload["trace_sha256"] != trace.metadata["trace_sha256"]:
        raise ValueError(f"identity manifest {path} does not bind its trace hash")
    if (
        isinstance(payload["steps"], bool)
        or not isinstance(payload["steps"], int)
        or payload["steps"] != 60
        or trace.metadata["steps"] != payload["steps"]
    ):
        raise ValueError(
            f"trace {trace.path} is not exactly 60 comparable C1 spec steps: "
            f"manifest={payload['steps']} observed={trace.metadata['steps']}"
        )
    if payload["phase"] != "C1":
        raise ValueError(f"identity manifest {path} is for {payload['phase']}, not C1")
    if not isinstance(payload["routes"], dict) or not payload["routes"]:
        raise ValueError(f"identity manifest {path} has no pinned routes")
    for route, calls in payload["routes"].items():
        if not isinstance(route, str) or not route:
            raise ValueError(f"identity manifest {path} has an invalid route name")
        if (
            isinstance(calls, bool)
            or not isinstance(calls, int)
            or calls <= 0
            or trace.get(route, [0])[0] != calls
        ):
            raise ValueError(
                f"trace {trace.path} route {route!r}: expected {calls}, "
                f"observed {trace.get(route, [0])[0]}"
            )
    return payload


def validate_pair(
    ref: Inventory, cand: Inventory, ref_meta: dict, cand_meta: dict
) -> None:
    for label, inventory in (("reference", ref), ("candidate", cand)):
        unexpected = {
            key: names
            for key, names in inventory.collisions.items()
            if not any(
                key == fam or key.startswith(fam)
                for fam in _SCOPED_FAMILIES
            )
        }
        if unexpected:
            names = ", ".join(sorted(unexpected))
            raise ValueError(
                f"{label} trace has unscoped normalization collisions: {names}"
            )
    for field in ("phase", "steps", "execution", "shapes", "work"):
        if ref_meta[field] != cand_meta[field]:
            raise ValueError(
                f"trace identity mismatch for {field}: {ref_meta[field]!r} != "
                f"{cand_meta[field]!r}"
            )
    if set(ref_meta["routes"]) != set(cand_meta["routes"]):
        raise ValueError("reference and candidate identity route sets differ")
    for trace, metadata in ((ref, ref_meta), (cand, cand_meta)):
        match = _DURATION.search(str(trace.metadata["trace_name"] or ""))
        if match is None:
            raise ValueError(f"trace {trace.path} has no parseable engine SHA")
        if (
            not metadata["sha"].startswith(match.group(1))
            and not match.group(1).startswith(metadata["sha"])
        ):
            raise ValueError(f"identity SHA for {trace.path} differs from traceName")
    for trace in (ref, cand):
        value = trace.metadata["record_shapes"]
        if isinstance(value, bool) or value != 1:
            raise ValueError("both traces must be captured with record_shapes=1")


def _verify_citations(citations: str, path: str, number: int, engine_root: Path | None) -> None:
    for citation in citations.split(","):
        source, line_text = citation.rsplit(":", 1)
        target = Path(source)
        if not target.is_absolute():
            cand_notes = _REPOSITORY / target
            cand_engine = (engine_root / target) if engine_root is not None else None
            if cand_notes.is_file():
                target = cand_notes
            elif cand_engine is not None and cand_engine.is_file():
                target = cand_engine
            else:
                target = cand_notes
        try:
            line_count = len(target.read_text().splitlines())
        except (OSError, UnicodeError) as exc:
            raise ValueError(
                f"invalid kernel waiver evidence {path}:{number}: {exc}"
            ) from exc
        line = int(line_text)
        if line <= 0 or line > line_count:
            raise ValueError(
                f"invalid kernel waiver evidence {path}:{number}: "
                f"{source}:{line} is outside the file"
            )


def read_waivers(path: str, *, engine_root: Path | None = None):
    if not path:
        return set()
    waived = set()
    for number, raw in enumerate(Path(path).read_text().splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = _WAIVER.fullmatch(line)
        if not match:
            if _REPLACE.fullmatch(line):
                continue
            raise ValueError(
                f"invalid kernel waiver {path}:{number}; expected "
                "KERNEL <normalized-name> <code.py:line> <reason> or "
                f"REPLACE <ref-group{_GROUP_SEP}...> -> "
                f"<cand-group{_GROUP_SEP}...> <code.py:line> <reason>"
            )
        _verify_citations(match.group(2), path, number, engine_root)
        waived.add(match.group(1))
    return waived


def _split_replacement_group(value: str) -> tuple[str, ...]:
    names = tuple(value.split(_GROUP_SEP))
    if not names or any(not name or name in names[:index] for index, name in enumerate(names)):
        raise ValueError(f"replacement group {value!r} contains an empty or duplicate name")
    return names


def read_replacements(path: str, *, engine_root: Path | None = None) -> dict[str, str]:
    if not path:
        return {}
    replacements: dict[str, str] = {}
    used: set[str] = set()
    for number, raw in enumerate(Path(path).read_text().splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = _REPLACE.fullmatch(line)
        if not match:
            continue
        refs = _split_replacement_group(match.group(1))
        cands = _split_replacement_group(match.group(2))
        current = set(refs) | set(cands)
        overlap = (used & current) | (set(refs) & set(cands))
        if overlap:
            raise ValueError(
                f"replacement group {path}:{number} reuses kernel(s): "
                f"{', '.join(sorted(overlap))}"
            )
        _verify_citations(match.group(3), path, number, engine_root)
        replacements[match.group(1)] = match.group(2)
        used.update(refs)
        used.update(cands)
    return replacements


def compare(
    ref,
    cand,
    *,
    min_ms: float,
    min_call_ratio: float,
    waive=(),
    replacements: dict[str, str] | None = None,
):
    waived = set(waive)
    repl = dict(replacements or {})
    replaced_refs: set[str] = set()
    replaced_cands: set[str] = set()
    replacement_lines: list[str] = []
    failures = 0
    for ref_group, cand_group in sorted(repl.items()):
        refs = _split_replacement_group(ref_group)
        cands = _split_replacement_group(cand_group)
        ref_rows = [ref.get(name, [0, 0.0]) for name in refs]
        cand_rows = [cand.get(name, [0, 0.0]) for name in cands]
        if all(row[0] for row in ref_rows) and all(row[0] for row in cand_rows):
            ref_calls = sum(row[0] for row in ref_rows)
            cand_calls = sum(row[0] for row in cand_rows)
            ref_ms = sum(row[1] for row in ref_rows) / 1e3
            cand_ms = sum(row[1] for row in cand_rows) / 1e3
            replaced_refs.update(refs)
            replaced_cands.update(cands)
            if cand_ms <= ref_ms * 1.05 + 0.5:
                replacement_lines.append(
                    f"REPLACED          {cand_ms - ref_ms:+8.1f} ms  "
                    f"n {ref_calls:6d}->{cand_calls:6d}  "
                    f"{ref_group} -> {cand_group}"
                )
            else:
                failures += 1
                replacement_lines.append(
                    f"REPL_SLOW         {cand_ms - ref_ms:+8.1f} ms  "
                    f"n {ref_calls:6d}->{cand_calls:6d}  "
                    f"{ref_group} -> {cand_group}"
                )
    ref_busy = 0.0
    cand_busy = 0.0
    for value in ref.values():
        ref_busy += float(value[1])
    for value in cand.values():
        cand_busy += float(value[1])
    if not math.isfinite(ref_busy) or not math.isfinite(cand_busy):
        raise ValueError("kernel inventory busy time overflows")
    lines = [f"ref busy {ref_busy / 1e3:.1f} ms, cand busy {cand_busy / 1e3:.1f} ms"]
    if isinstance(ref, Inventory) and isinstance(cand, Inventory):
        lines.append(
            f"ref span {ref.metadata['span_us'] / 1e3:.1f} ms, "
            f"cand span {cand.metadata['span_us'] / 1e3:.1f} ms"
        )
    lines.extend(replacement_lines)
    keys = set(ref) | set(cand)
    for key in sorted(
        keys,
        key=lambda name: -abs(
            cand.get(name, [0, 0])[1] - ref.get(name, [0, 0])[1]
        ),
    ):
        if key in replaced_refs or key in replaced_cands:
            continue
        r, c = ref.get(key, [0, 0.0]), cand.get(key, [0, 0.0])
        delta_ms = (c[1] - r[1]) / 1e3
        tag = None
        if r[0] and not c[0] and r[1] / 1e3 >= min_ms:
            tag = "MISSING"
        elif c[0] and not r[0]:
            # New work requires an explicit, reviewed replacement mapping. A
            # small unexpected fallback is still not safe to accept.
            tag = "NEW"
        elif (
            r[0]
            and c[0]
            and r[1] / 1e3 >= min_ms
            and c[0] / r[0] <= min_call_ratio
        ):
            tag = "RARER"
        elif (
            r[0]
            and c[0]
            and abs(delta_ms) >= min_ms
            and (c[1] / c[0]) > 1.15 * (r[1] / r[0])
        ):
            tag = "SLOWER"
        if tag:
            is_waived = key in waived and tag not in ("NEW",)
            failures += int(not is_waived)
            lines.append(
                f"{tag:8s}{' (waived)' if is_waived else '':9s} "
                f"{delta_ms:+8.1f} ms  n {r[0]:6d}->{c[0]:6d}  {key}"
            )
    lines.append(f"RESULT {'FAIL' if failures else 'PASS'} {failures}")
    return failures, lines


def _finite_nonnegative(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise argparse.ArgumentTypeError("must be a finite non-negative number")
    return number


def _finite_ratio(value: str) -> float:
    number = _finite_nonnegative(value)
    if number > 1:
        raise argparse.ArgumentTypeError("must be between 0 and 1")
    return number


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("ref")
    parser.add_argument("cand")
    parser.add_argument("--min-ms", type=_finite_nonnegative, default=2.0)
    parser.add_argument(
        "--min-call-ratio",
        type=_finite_ratio,
        default=0.95,
        help="fail RARER when candidate calls are at or below this reference fraction",
    )
    parser.add_argument("--ref-identity", default="")
    parser.add_argument("--cand-identity", default="")
    parser.add_argument(
        "--waive",
        default="",
        help="strict KERNEL/REPLACE waiver file; unmapped NEW kernels cannot be waived",
    )
    parser.add_argument(
        "--engine",
        default="",
        help="optional engine worktree root for resolving relative waiver code citations",
    )
    parser.add_argument(
        "--unverified",
        action="store_true",
        help="diagnostic only; disables paired identity binding and must not qualify",
    )
    args = parser.parse_args()
    try:
        ref, cand = load(args.ref), load(args.cand)
        if not args.unverified:
            ref_meta = load_identity(ref, args.ref_identity)
            cand_meta = load_identity(cand, args.cand_identity)
            validate_pair(ref, cand, ref_meta, cand_meta)
        engine_root = Path(args.engine) if args.engine else None
        waived = read_waivers(args.waive, engine_root=engine_root)
        replacements = read_replacements(args.waive, engine_root=engine_root)
        failures, lines = compare(
            ref,
            cand,
            min_ms=args.min_ms,
            min_call_ratio=args.min_call_ratio,
            waive=waived,
            replacements=replacements,
        )
    except (AttributeError, KeyError, OSError, OverflowError, TypeError, ValueError) as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2
    if args.unverified:
        lines = [line for line in lines if not line.startswith("RESULT ")]
        print("\n".join(lines))
        print(f"RESULT UNVERIFIED {failures} (diagnostic only)")
        return 3
    print("\n".join(lines))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
