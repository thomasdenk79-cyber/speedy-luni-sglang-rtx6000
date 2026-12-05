# H4 MTP to FP4-Local format

## Summary

`/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local-H4` replaces every `mtp.*` tensor in
`/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local` with the public H4 head while retaining the
FP4-Local checkpoint layout.

- Base MTP tensors: **4,637 / 4,637 names present with exact dtype and shape parity**.
- H4 source: `h4-mtp.safetensors`, 31 BF16 tensors.
- New output: 29 BF16 non-expert tensors and 512 experts expanded to 4,608 NVFP4 tensors.
- CPU conversion only; CUDA was hidden and no Podman container was used.
- Unchanged files are symlinks; only the rewritten MTP index and nine new MTP shards are regular
  files. The output uses 1.6 GiB of new data.

## Base format

FP4-Local stores its 4,637 `mtp.*` tensors in two base shards:

| Tensor family | Count | On-disk dtype | Shape |
|---|---:|---|---|
| Non-expert MTP tensors | 29 | BF16 | H4 shapes; copied unchanged from H4 |
| `experts.<i>.gate_proj.weight` | 512 | U8 | `[640, 1280]` |
| `experts.<i>.up_proj.weight` | 512 | U8 | `[640, 1280]` |
| `experts.<i>.down_proj.weight` | 512 | U8 | `[2560, 320]` |
| gate/up/down `weight_scale` | 1,536 | E4M3 FP8 | gate/up `[640,160]`; down `[2560,40]` |
| gate/up/down `weight_scale_2` | 1,536 | FP32 | scalar `[]` |

The U8 weights pack two E2M1 values per byte, low nibble first. Every scale covers 16 input
columns. The 512 gate/up global-scale pairs in the original checkpoint are byte-for-byte equal,
which proves ModelOpt quantized H4's fused `gate_up_proj` as one gated pair.

### CSF

`config.json` declares ModelOpt `MIXED_PRECISION` and marks the 48 target-model routed expert
layers (`model.language_model.layers.*.mlp.experts`) with:

- `quant_algo: NVFP4`
- `group_size: 16`
- `weight_scale_encoding: csf`

Those target expert scales are stored as `weight_scale.nvfp4_csf_fixed` (U8) plus
`weight_scale.nvfp4_csf_exceptions` (U32). The MTP entry is instead
`mtp.layers.48.mlp.experts` with `quant_algo: W4A16_NVFP4`, group 16, and **no CSF encoding**.
No MTP tensor uses a CSF stream suffix. All 1,536 MTP block scales are plain E4M3 FP8
`weight_scale` tensors.

The loader accepts this layout by construction:

- `python/sglang/srt/layers/quantization/nvfp4_csf.py` replaces only names ending in the two CSF
  stream suffixes; ordinary `weight_scale` names pass through unchanged.
- `python/sglang/srt/model_loader/loader.py` invokes that decoder for mixed-precision checkpoints
  before renaming, so target CSF streams become plain scales while MTP plain scales are preserved.
- `python/sglang/srt/layers/quantization/modelopt_quant.py` allocates linear MTP
  `[N, K/16]` scales and swizzles them with `swizzle_blockscale` only after loading, for the
  selected GPU backend. Therefore this converter emits the original unswizzled checkpoint layout,
  not the runtime swizzle.

## H4 split order

H4 stores:

- `mtp.layers.0.mlp.experts.gate_up_proj`: BF16 `[512,1280,2560]`
- `mtp.layers.0.mlp.experts.down_proj`: BF16 `[512,2560,640]`

The Qwen4-Exp loader in `python/sglang/srt/models/qwen4_exp.py` is authoritative for the order:
`loaded_weight.chunk(2, dim=-2)` produces gate first and up second, then loads them as `w1` and
`w3`. `tools/h4_to_fp4local.py` splits rows in that order for every expert and preserves H4's
expert index.

## Quantization recipe

For each expert, the converter uses the ModelOpt recipe implemented in the engine's offline/online
NVFP4 paths:

1. `gate_up_scale_2 = amax(abs(gate_up_proj)) / (6 * 448)`. Gate and up receive this same global
   FP32 scalar. Down receives its own `amax(abs(down_proj)) / (6 * 448)`.
2. For each 16-element block,
   `block_scale = round_e4m3(amax_block / 6 * (1 / global_scale))`.
3. Normalize each value by the rounded E4M3 block scale times the global scale and round to the
   nearest E2M1 level with ties-to-even behavior.
4. Set the low nibble from even input K and the high nibble from odd input K.
5. Store block scales in canonical linear `[N,K/16]` layout and the global scale as scalar FP32.

The tool refuses before output is published if the H4 expansion does not reproduce all 4,637 base
MTP names with identical final dtypes and shapes. It stages output in a sibling directory and
atomically renames it to the requested `--out` path only after a second safe-tensor parity check.

## Output layout

The new index redirects every `mtp.*` name to these files at the model root:

- `h4-mtp-dense.safetensors`
- `h4-mtp-experts-000-063.safetensors`
- `h4-mtp-experts-064-127.safetensors`
- `h4-mtp-experts-128-191.safetensors`
- `h4-mtp-experts-192-255.safetensors`
- `h4-mtp-experts-256-319.safetensors`
- `h4-mtp-experts-320-383.safetensors`
- `h4-mtp-experts-384-447.safetensors`
- `h4-mtp-experts-448-511.safetensors`

Every other model-directory entry, including `tensors/`, `config.json`, tokenizer files, and the
chat template, is a symlink to the FP4-Local base. The index remains a regular rewritten file.

## Validation

### Tensor parity

- Final MTP tensor names: **4,637 / 4,637**.
- Final dtype and shape matches: **4,637 / 4,637**.
- H4 transformed expert projections: **1,536 NVFP4 weight tensors**; 512 each for gate, up, and
  down.
- Original global gate/up scales are paired identically for **512 / 512** experts; the converted
  head preserves this property.

### NVFP4 dequantization error

Metric: L2 relative error, `||dequantized - H4 BF16||2 / ||H4 BF16||2`, measured per converted
expert projection tensor.

| Projection | Tensors | Median | Max |
|---|---:|---:|---:|
| all | 1,536 | 0.0946658179 | 0.0951652005 |
| gate_proj | 512 | 0.0945798531 | 0.0950091332 |
| up_proj | 512 | 0.0946825072 | 0.0950952917 |
| down_proj | 512 | 0.0947890244 | 0.0951652005 |

### Scale ranges

Overall `weight_scale_2` ranges are identical in this checkpoint summary:

| Source | Min | p01 | p50 | p99 | Max |
|---|---:|---:|---:|---:|---:|
| old FP4-Local | 4.468645420274697e-05 | 6.285167910391465e-05 | 1.3224284339230508e-04 | 3.0517578125e-04 | 5.173456156626344e-04 |
| new H4 | 4.468645420274697e-05 | 6.285167910391465e-05 | 1.3224284339230508e-04 | 3.0517578125e-04 | 5.173456156626344e-04 |

Decoded plain E4M3 block-scale summary:

| Projection | Source | Min | p01 | p50 | p99 | Max |
|---|---|---:|---:|---:|---:|---:|
| all | old | 3.5 | 16 | 48 | 128 | 448 |
| all | new | 3.5 | 16 | 48 | 128 | 448 |
| gate_proj | old | 3.5 | 15 | 44 | 120 | 448 |
| gate_proj | new | 3.5 | 15 | 44 | 120 | 448 |
| up_proj | old | 3.75 | 16 | 48 | 128 | 448 |
| up_proj | new | 4 | 16 | 48 | 128 | 448 |
| down_proj | old | 4 | 20 | 56 | 144 | 448 |
| down_proj | new | 4 | 20 | 56 | 144 | 448 |

### New shard SHA-256

| File | Bytes | SHA-256 |
|---|---:|---|
| `h4-mtp-dense.safetensors` | 181,140,368 | `92c211d87dc25f5b86abab8654ff138476f2780ae119196bffa00990960dfc32` |
| `h4-mtp-experts-000-063.safetensors` | 177,014,480 | `808b131b6fd8cacf48ca903becc6f8a16ed5a6bcef141cd0eb1e91c3fc85cd5a` |
| `h4-mtp-experts-064-127.safetensors` | 177,014,824 | `196249804fad9a11f322405aaf4af8cf9c6d7bde540e33776927380d6e187353` |
| `h4-mtp-experts-128-191.safetensors` | 177,015,144 | `32fb0ec77b1deab13e243cd22f6f2a314dbb6f4a04f1eb3e4bfc4c8829a84281` |
| `h4-mtp-experts-192-255.safetensors` | 177,015,144 | `c11802c055f276ff48885977884a7a73ef97279a075170dd6c39b474896bc5de` |
| `h4-mtp-experts-256-319.safetensors` | 177,015,144 | `38dc9fa395393bf9775801963586e573291dbe780d0096ed1bdfdd8636ecebaf` |
| `h4-mtp-experts-320-383.safetensors` | 177,015,144 | `ebbb120e1dc6ba62b7281f149a3e8deee0a81f017562c8fa8c7e4dec3d012de2` |
| `h4-mtp-experts-384-447.safetensors` | 177,015,144 | `63f4f13e9fa27cafdf78ec2804ea5d1cf4a84d3d1f909e66ff54e9b52b9c758c` |
| `h4-mtp-experts-448-511.safetensors` | 177,015,144 | `6590ebbbb9c537ae33d5411d6f35b5b6c8988dce849f7f311cd1e761f62b90d9` |

## Reproduce the conversion

Use a CPU-capable Python environment with `torch`, `safetensors`, and NumPy. The script forces
`CUDA_VISIBLE_DEVICES` to an empty value before importing Torch:

```bash
/home/z000g9hu/orapg-lab-backup/srv/edi-repos/ora2postgres/bench/gpu-models/.venv/bin/python \
  /srv/community-repos/speedy-wt/h4conv/tools/h4_to_fp4local.py \
  --base /srv/llm-models/Qwen3.8-Flash-Next-FP4-Local \
  --head /srv/llm-models/Qwen3.8-Flash-Next-MTP-H4/h4-mtp.safetensors \
  --out /srv/llm-models/Qwen3.8-Flash-Next-FP4-Local-H4
```

The referenced backup venv was available in this environment; when using the supplied container
image, run the same command with `/opt/speedy/venv/bin/python` and CPU-visible-only mounts. The tool
refuses to continue if CUDA becomes visible.

## Serve instructions

Print and inspect the current A0.5 command without starting a GPU process:

```bash
TARGET_MODEL=/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local-H4 \
  /srv/community-repos/speedy-wt/A05/serve-fast.sh wa --print
```

When the GPU is free, start the same selected model with:

```bash
TARGET_MODEL=/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local-H4 \
FLASH_NEXT_EDITION=normal \
  /srv/community-repos/speedy-wt/A05/serve-fast.sh wa
```

The launcher supplies `--quantization modelopt_fp4` for the target and
`--speculative-draft-model-quantization modelopt_fp4` for the embedded MTP draft. It also selects
`NEXTN`, the MTP token map, and the current adaptive configuration.

## Checks performed

```text
python -m py_compile tools/h4_to_fp4local.py  -> PASS
converter tensor parity                         -> 4637/4637
converter refusal when --out exists             -> implemented before staging
serve-fast.sh wa --print                        -> PASS; argv points at TARGET_MODEL H4 path
```

## Open risks

- No GPU load or inference smoke test was run because the task forbade using the busy GPU and
  Podman containers. Static loader compatibility and tensor parity are complete, but runtime
  load, acceptance length, and throughput remain unverified.
- The up-projection decoded block-scale minimum is 4.0 for H4 versus 3.75 in the original MTP;
  the rest of the summarized ranges are unchanged and both remain valid E4M3 values.
- A failed experimental build with separate gate/up global scales was preserved, not deleted, to
  comply with the do-not-delete requirement. It is at
  `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local-H4-separate-w13-scales-DO-NOT-USE` and must not be
  served. The requested final folder above is the corrected shared-w13-scale build.
