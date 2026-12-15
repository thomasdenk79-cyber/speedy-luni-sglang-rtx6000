# U2 | R4 restore report - Speedy on hp (2026-12-15)

Task source: `docs/tasks-2026-12-12.md` ("Restore Speedy first", R1-R4). Status: filled at chain
completion (verify -> manifest -> engine commit -> R2 -> R3) on 2026-12-15.

## 1. Endpoint and alias
- Engine: READY `http://127.0.0.1:30000/v1` (container `speedy-prod`, GPU 1, image `443937ab`)
- Gateway alias: `qwen3.8-flash-next` via LiteLLM :4000
- Route fix (R3): `FLASH_NEXT_API_BASE=http://127.0.0.1:30000/v1` (was stale
  `192.168.0.203:30001`, forwarder inactive). Backup
  `~/.config/llm-infra/litellm.env.bak-20261215T164753Z`; one litellm restart;
  liveliness OK; route test HTTP 200.

## 2. Image identity (owner decision B, deploy manifest = SSOT)
- `container/deploy/u2-image-manifest.json` current.*:
  - image_id_full: `b45f97c6cca05c3aef27986b7d5a8c9d869badc2f99b3c205a54b3e6d54fac6c`
  - image_tag: `localhost/speedy-sglang-base:443937ab` (converged nightly stack:
    torch 2.14.1+cu130, triton 3.8.0, flashinfer 0.7.5.post1, sglang-kernel
    0.4.11+cu130, cutlass-dsl 4.8.1 - see rebuild report rounds 4-5)
  - base digest: `sha256:0eee3094c71518ad31d011a594ae6ed6de72959ee07e318cb31cffe71690e90c`
    (public pinned `nvidia/cuda:13.0.2-devel-ubuntu24.04`)
  - verification: PASS 2026-12-15T15:56:48Z (`verify-20261215T155648Z.log`)
- Engine phase 2: branch `u2/hp-image-identity-2026-12-15`, commit
  `08b5da5cf4515f0e7be6fd21f751f9eb1ec7d914` (pushed; `SPEEDY_DEPLOY_IMAGE_ID`
  required, overlay MANIFEST image_id = new 64-hex; tree/file hashes untouched)

## 3. R2 launch parameters (checklist)
- C4, max-total-tokens 1,000,000, prefill chunk 4096, LOWM/Persistent/V3 OFF, mem 0.92, conc 4
- flock gpu.lock, port 30000, `SPEEDY_EXPECT_SHA` = engine HEAD `08b5da5cf451`
- `run-u2.sh --print` dry-run EXIT 0 (argv verified); watchdog 30-min readiness rule applied

## 4. Test counts
- Repo tests: 12/12 `tests.test_run_u2`
- R3 smoke (r3-smoke.sh): **6/6 PASS** (health, alias, deterministic text, tool-call
  JSON args, 4-concurrent 200x, litellm route 200)
- Kernel smoke (verify-hp-image.sh): PASS (CUDA 13.0, torch 2.14.1+cu130, triton 3.8.0
  + kernel smoke, flashinfer 0.7.5.post1, nixl-cu13 1.4.0, sgl_kernel, SM120, matmul)

## 5. Rollback
- Procedure: `docs/u2/reports/U2-R1-inventory-2026-12-15.md` (restore previous litellm.env backup,
  stop container, previous manifest state `historical_original` preserved)
- **Rollback record 2026-12-15**: watchdog deadline (30 min) fired 16:40Z; rollback asset
  `13a05020f335` (speedy-nightly-base:47c790c8) NOT present on host -> rollback not executable;
  per owner rule the failing step was captured, the single boot kept running (no restart loop),
  and it reached READY ~16:43Z (35 min total). Details: R1 report, rollback-record section.
- litellm.env backup kept for route rollback (R3).

## 6. Outstanding failures / deviations
- Build deviation: built from main notes checkout (review suggested separate worktree) - documented
- R2 boot exceeded the 30-min watchdog deadline by ~5 min before READY: JIT compilation of the
  new stack (triton 3.8.0 / flashinfer 0.7.5.post1 / kernel 0.4.11) ran ~30 min; boot was
  actively progressing (compiler at ~100% CPU, JIT cache growing, 0 real errors), single boot,
  no restart loop. Deadline rule + missing rollback asset documented in R1.
- r3-smoke.sh harness fixes (ops script, /srv/llm-cache/speedy): (a) deterministic-text check
  needed max_tokens 512 - the model is a reasoning model, 32 tokens were fully consumed by
  `reasoning_content` (content empty, finish_reason=length; engine correct); (b) 4-concurrent
  HTTP codes concatenated without newline separators (false negative). Both fixed, then 6/6.
- Caddy :443 -> litellm 502 (since 05:58Z): RESOLVED outside this chain by the llm-proxy
  owner session - root cause was Caddy auto_https trying to bind :80 for redirects; fix
  `auto_https disable_redirects` in global options (llm-proxy container, host network,
  healthy). Verified 16:58-17:01Z: `https://littlem.hp` 200 in 5 ms, `homepage.hp` 200
  (initial 400 was a transient post-restart artifact), R3 gateway->engine route still 200.
  Warm-up: `llm-backend-warmup.timer` (30 s) extended with Speedy `:30000/health`
  (was 8088 + 30032); OpenCode-config switch to littlem.hp: owner decision 2026-12-15 =
  KEEP AZURE (littlem.hp stays local-client-only, Windows hosts).
- Download chain: NVIDIA ckpt verified; ERNIE (DL-3) downloaded + sha256 verified 16:4xZ;
  DL-4 DeepSeek-V4.1-Flash-1214-STQ-2.5-Basalt downloading (139 parts / 364.9 GiB,
  revision b7fee108 pinned, --continue).
