# E5 first boot on P16 (2026-12-02)

Engine `speedy/next` = `lkg-sm120-f9bf31a` + commit "qwen4_exp: read FP8 PLE storage from ModelOpt
quantized_layers". Image `localhost/speedy-sglang-base:3396b2da`. Checkpoint
`nvidia/Qwen3.8-Flash-Next-NVFP4@fc694b54`. Launcher `container/run.sh`.

## Result
| Item | Value |
|---|---|
| Ready | 2131 s first start (FlashInfer autotune 27 min at `FLASHINFER_NINJA_JOBS=2`, now cached under `<cache>/home/.cache/sglang/flashinfer/autotune`) |
| Smoke config | `SPEEDY_MEM_FRACTION=0.95 SPEEDY_MAMBA_SLOTS=16` (NOT a measurement config) |
| KV pool | 232,704 NVFP4 tokens (target >= 932K) |
| Host RAM peak | 77 of 78 GB (PLE table 45 GB pinned shm) |
| Correctness | 20/20 arithmetic, coherent code |
| C1 decode | ~110 tok/s, accept len 1.5-1.8, accept rate 0.17-0.27 (donor on RadixArk: 347-450 tok/s, accept len ~2.75) |

## Failures fixed on the way
1. Adaptive config missing -> restored `--speculative-num-steps 15 --speculative-num-draft-tokens 16 --speculative-adaptive-config /opt/sglang/adaptive/w16_c4.json`.
2. PLE table built as BF16 95 GiB on GPU -> engine fix (FP8 from `quantized_layers`) + `SGLANG_RND_PLE_META=1`.
3. "No GPU memory for KV" -> target weights take 81.3 GB on GPU with this checkpoint (RadixArk ~74.5 GB); 48 Mamba slots (~10 GB) no longer fit.
4. Host OOM kill during autotune -> `MAX_JOBS=2 FLASHINFER_NINJA_JOBS=2`, autotune cache persisted via container `HOME`.
5. Exporting `HOME` in the launcher redirected podman storage -> pass `HOME` only into the container.

## Open (judge task E6, before any benchmark)
- Draft mismatch: NVIDIA ships the MTP head as FP8 (`model-fp8-mtp-ple.safetensors`); launcher passes
  `--speculative-draft-model-quantization modelopt_fp4` (last of two). Test `unquant`/FP8 path, token map
  `public_49152` vs `public_32768`, and the H4 BF16 head.
- Qualified donor arm flags not yet set: `SGLANG_QSA_NVFP4_DECODE=cake`, `SGLANG_QSA_NVFP4_SCRATCH=bf16`,
  `SGLANG_DONOR_SM120_SWIGLU=1`, `SGLANG_FLASHINFER_MOE_FUSED_FINALIZE=0`, `SGLANG_LINEAR_ATTN_NVFP4=1`
  (see `speedy-evidence-2026-11-27/q22-sidecar.json`). Cake package identity here `5f4bfd3b...` vs
  qualified `bdfc1299...`.
- GPU memory: find the +6.8 GB vs RadixArk (which layers stay BF16 in the 292 `exclude_modules`;
  does `--qwen4-exp-dense-fp8` apply under `modelopt_mixed`?).
- Host RAM: 77/78 GB peak leaves no room for HiCache; page cache of the 124 GB checkpoint + 45 GB PLE.

## Attempt 7 (donor arm flags, draft quant inherited)
- Ready 2391 s (second autotune pass ~30 min for the new kernel shapes; cache persisted).
- `SGLANG_QSA_NVFP4_DECODE=cake skipped: package not loadable` -> **E4 did not build Cake**: `<cache>/cake`
  holds only `identity.sha256`. E4 "success" was false; rebuild with `scripts/cake_qsa/build_cake_qsa_sm120.py`.
- MTP loads cleanly (`modelopt_mixed`, category `mtp_dense`, embed table bit-exact).
- C1 decode still ~112 tok/s; accept len 1.7-2.1, accept rate 0.23-0.37. Step time ~16 ms is fine;
  **draft acceptance is the bottleneck** (donor/RadixArk needed ~3x more accepted tokens per step).
- Next A/B (one variable each, same smoke config): token map `public_32768` vs `public_49152` vs none;
  adaptive `w16_c1.json` vs `w16_c4.json` vs fixed steps 3/4; H4 BF16 head (needs conversion of the
  FP8 MTP slot); thinking on vs off prompts.
- GPU lock note: `podman run -d` hands fd 9 to conmon, so the lock is held while the container runs.
  Stop the container before taking the lock.
