# U2-G1 failed-boot fix

- Failed candidate: `2beead092a5182412b9d8734eb4c8fd90dde512d`.
- Fix-forward candidate: `3630d016e754d3a439f7837f6567aea2e81eadb4`.
- Engine commit: `3630d016e75`, one patch on `origin/u2/wip`.
- Failure: `ImportError: cannot import name 'alloc_registered_mmap'` during PLE construction.
- Root cause: A05 integrated the PLE mmap/early-read caller but its U2 `pool_host/common.py` port omitted the donor allocator and `HostPinTask` contract.

## Repair

Restored the Linux/CUDA contract used by `qwen4_exp.py`:

- `HostPinTask` for asynchronous PLE allocation/pinning;
- `alloc_registered_mmap` for anonymous/private/THP host tables;
- `alloc_registered_memfd` for early-reader table ownership;
- finalizers that keep registration until the storage's last tensor/view dies;
- fd ownership and cleanup.

The launcher's existing default `SGLANG_PLE_HOST_ALLOC=anon` and async pin route are now import-complete. No output-changing MoE route was enabled.

## Evidence

- Pinned-image CPU suite: 13/13 passed.
- Tests cover background task join, writable mmap, view-safe finalization, and memfd ownership/close.
- `git diff --check 2b71d22d6a0..3630d016e75`: PASS.
- Immutable detached worktree, Rust extensions built, VT/VTOEA overlays assembled.
- HP/Qwen4 independent diff review: PASS after follow-up; no real findings remained.
- P16 task: Basalt produced a bounded LAB handoff, but SSH execution is blocked by host-key verification. No P16 change was claimed.

## Gate note

The local `qwen3.8` reviewer endpoint is unavailable because the first G1 boot failed and the runbook forbids restoring an older engine. The failed-boot rule therefore uses MAI fix-forward plus HP/Qwen4 independent review before retrying the newest candidate. The full local dual-review requirement resumes as soon as the candidate is healthy.
