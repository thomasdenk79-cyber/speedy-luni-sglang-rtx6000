# Speedy architecture review · 12 December 2026

**Decision.** Retain upstream U2 and the NVIDIA FP4-Local target. Freeze the measured stock route as control. Give Basalt one bounded comparison on the same RTX PRO 6000. Do not select a new backend from Qwen4 numbers. The [plan](../plan-2026-12-12.md) and [cards](../tasks-2026-12-12.md) own execution.

Scope — notes [71b8ef9](https://github.com/thomasdenk79-cyber/speedy-luni-sglang-rtx6000/tree/71b8ef9cabf659492839affffa4a1dd7151f6740), engine [fe535a8](https://github.com/thomasdenk79-cyber/sglang/tree/fe535a818ecd4d98d552ab65b4eee5fa32aefd15/python/sglang/srt), selected source paths and retained reports. CPU probes below are new. No GPU run, raw host logs, local model shards or Basalt build were available for verification.

## Evidence and budget

[U2-31a](../u2/reports/U2-31a-qualification-2026-12-11.md) recorded three warm repeats at 1M pool, stock MoE, HiCache off. C1 aggregate 233.7 vs decode 287.1 tok/s, C4 aggregate 487.1 vs decode 145.1. TTFT medians 177.1/196.5 ms. C8 is unqualified here. GSM8K 247/243 and MMLU 230/220 correct out of 250 (thinking on/off) do not measure code edits or tool arguments. There is no demonstrated checkpoint-induced regression here.

M2 requires +58.3% C1 and +45.8% C4 throughput, equivalent to cutting fixed-work wall time by 36.8% and 31.4%. Even a 2× kernel needs 73.7%/62.8% of the respective critical path to do this alone. Use end-to-end time, account for overlap, and remeasure accepted output per verification step when speculation changes. The persistent path lost 11/12 microbench cases and uses different arithmetic. Leave it off. Rank imports by measured removable milliseconds per engineering day.

## Findings and reproduction

1. **P0 · Rollback could select an empty engine.** [Smoke](../../tools/u2_smoke.py#L63) only requires a text key. CPU reproduction from the notes root, with no server:

   ```bash
   python3 - <<'PY'
   import sys, tempfile
   from tools import u2_smoke as s
   with tempfile.TemporaryDirectory() as tmp:
       sys.argv = ['smoke', '--output', tmp + '/out']
       s.post = lambda *a, **k: (dict(choices=[dict(text='')], usage=dict(completion_tokens=0)), 0.01)
       print(s.main())
   PY
   ```

   Observed 20 requests and exit 0. Separate liveness from validated output and promotion. Include a positive fixture and reject blanks, zero tokens, malformed payloads and bad sentinel answers. A failed candidate must leave the previous manifest intact.

2. **P0 · Benchmark qualification.** In an isolated CPU execution of [the results block](../../tools/bench-run.sh#L700) with a single results.json, C1 and C4 each ok=requests=48, aggregate_tps set to NaN, true or 234.0 in turn, all three returned an empty failure list. This tests that block only. Python bool is numeric and NaN fails the <= 0 check. Reject non-finite, boolean and nonpositive values, duplicate levels and missing repeats. The [sampler](../../tools/bench-run.sh#L432) excludes speculative counters and [checks](../../tools/bench-run.sh#L749) resets without reconciling traffic. A warm label alone cannot establish a cache hit.

3. **P0 · Launch drift.** [Launcher](../../container/run-u2.sh#L71) leaves the token cap unset and defaults to chunk 8192/table on. U2-31a used 1M/4096/off. [MTP](https://github.com/thomasdenk79-cyber/sglang/blob/fe535a818ecd4d98d552ab65b4eee5fa32aefd15/python/sglang/srt/models/qwen4_exp_mtp.py#L517) can reject the table and continue on the live path. Verify actual activation and sampled rows. Treat fallback as an invalid A/B arm. [Memory ledger](../u2/reports/U2-36-memory-ledger-2026-12-11.md) records an mlock failure and mmap fallback in a probe. Record actual pinned bytes and page faults on each boot.

4. **P1 · Checkpoint boundary.** [Launcher](../../container/run-u2.sh#L26) checks path and .source. [PLE loader](https://github.com/thomasdenk79-cyber/sglang/blob/fe535a818ecd4d98d552ab65b4eee5fa32aefd15/python/sglang/srt/models/qwen4_exp.py#L3928) validates encountered NVFP4 groups. Test dropping an entire expected group as well as a shard and global scale. The local loop alone cannot prove coverage of absent groups. [Optional dense cache](https://github.com/thomasdenk79-cyber/sglang/blob/fe535a818ecd4d98d552ab65b4eee5fa32aefd15/python/sglang/srt/layers/quantization/nvfp4_dense.py#L82) uses filename, size and second-resolution mtime in its shard signature. Test equal-size replacements with preserved timestamps if enabled. No evidence that this optional packer ran in the control. Bind derived packs to source hashes and packing schema. Distinguish original model weights, runtime activation arithmetic, KV format and draft weights.

5. **P1 · Capacity and replay.** At the ledger estimate of 7,931 B/token, 1.0M → 1.5M costs about 3.69 GiB before other allocations. [QSA](https://github.com/thomasdenk79-cyber/sglang/blob/fe535a818ecd4d98d552ab65b4eee5fa32aefd15/python/sglang/srt/mem_cache/qsa_kv_pool.py#L343) distinguishes compressed pages from per-request pending keys and RoPE. Test partial compression groups and recycled slots, including Mamba and scale state. Require restore or deterministic reconstruction. For tiering, count distinct transfers and replayed steps separately. A full 14 ms replay in 5% of steps already adds 0.70 ms on average, above the 0.43 ms budget at 3% throughput loss, even with free transfers. This is a sensitivity example, not a measured miss rate. Never commit partial KV, recurrent state or sampled output twice.

## Decision rule

Use the same anonymized requests and external timing for both backends. If Basalt only accepts a requantized target, retain it as a separate experiment. If it wins C1 alone, investigate its draft/verify path. If it wins C4 alone, investigate scheduling. If it wins both under the same quality and capacity constraints, report a deployment option for owner review. Keep REQ-09 in force.
