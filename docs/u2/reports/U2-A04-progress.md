# U2-A04 progress (pending final ownership audit)

- `u2/wip` start: `4055fbae1a6`
- Current: `aeee62eb4d4`; 15 commits pushed, worktree clean, remote=head.
- Every landed commit carries `Family: QFN-U2-QSA-KV`.
- B02 #55385: `9a3428cecd8`, 4 paths incl. regression test, pinned-image CPU unittest PASS.
- Landed vertical features: Triton decode helper, Mamba recovery fence, FP8 KV store, QSA graph/ring, indexer/MQA sparse attention, compressed addressing/pool host, allocator/host pool, staged transfer fence, FP8 store gate, QSA env keys, pending-ring sizing, benchmark source.
- REF-inconsistent DSA tokenwise module deferred in manifest; REF config does not export imported symbol.
- Remaining diff vs REF in `kv_cache_configurator.py` and `memory_pool.py` is under an Opus hunk-ownership audit; A04 is not accepted until that audit PASSes or required hunks land.
