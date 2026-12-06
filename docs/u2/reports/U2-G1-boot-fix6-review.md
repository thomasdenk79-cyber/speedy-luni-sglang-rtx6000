# U2-G1 target VT storage registration

- Orchestrator: `mai-code-2`.
- Failed candidate: `c244dc7c2ee73c0de69cf68b927bef608e4c1e9d`.
- Fix candidate: `64728c8b62052ebfc6d288d0ce3ea722efb7c8da`.
- Evidence: `/srv/llm-cache/speedy/u2-logs/run-c244dc7c2ee7-20261206T174503Z`.

## Progress and failure

The sixth boot proved the prior speculative-kernel closure. It loaded target and draft weights, allocated both 317,248-token KV pools, initialized the 256-row context vocabulary, prepared FP8/NVFP4 draft heads, built the 248,320-row embed table bit-exact, and warmed GDN kernels. At graph validation it failed with `DL target has no registered length storage` because the target Qwen4 model lacked `_vt_lengths`.

## Repair

`64728c8b620` restores the target-side hunk from A05 donor `4fded068fc1`:

- enforce the VT Qwen4 topology/backend/quantization preconditions;
- after model construction, register `_vt_lengths = length_buffer(self.embed_tokens.weight.device)` before any CUDA graph capture.

The draft side and validator already use the same global `vt_kernels.length_buffer` singleton. No route is disabled and no output path changed.

## Gates

- Pinned-image CPU suite: 46 passed + 31 subtests.
- Pinned-image compile, ruff, and `git diff --check`: PASS.
- Immutable worktree rebuilt Rust extensions and assembled VT/VTOEA overlays.
- MAI source audit: **PASS**; the missing producer now satisfies the exact validator consumer.
- Independent MAI session review: **PASS**, P0/P1/P2 none. Patch matches the A05 donor and is scoped behind `_VT_TAU > 0`.

## Gate decision

Clearing requires the independent review PASS. GPU graph validation remains the next proof; no older engine may be restored. HP Basalt is not used for this retry because another agent currently owns that test endpoint.
