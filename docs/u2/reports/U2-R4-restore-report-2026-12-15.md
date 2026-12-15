# U2 | R4 restore report - Speedy on hp (2026-12-15)

Task source: `docs/tasks-2026-12-12.md` ("Restore Speedy first", R1-R4). Status: skeleton,
filled at chain completion (verify -> manifest -> engine commit -> R2 -> R3).

## 1. Endpoint and alias
- Engine: `PENDING` (expect `http://127.0.0.1:30000/v1`, container `speedy-prod`, GPU 1)
- Gateway alias: `qwen3.8-flash-next` via LiteLLM :4000
- Route fix (R3): `FLASH_NEXT_API_BASE` `PENDING` (was stale `192.168.0.203:30001`, forwarder inactive)

## 2. Image identity (owner decision B, deploy manifest = SSOT)
- `container/deploy/u2-image-manifest.json` current.*:
  - image_id_full: `PENDING` (only after `verify-hp-image.sh` passes)
  - image_tag: `localhost/speedy-sglang-base:d9cf54f0`
  - base ref/digest, input hashes, toolchain: pre-filled at `a663847`
- Engine phase 2: branch `u2/hp-image-identity-2026-12-15`, commit `PENDING`
  (`tools/assemble_flashinfer.py` requires `SPEEDY_DEPLOY_IMAGE_ID`, no default; overlay MANIFEST 64-hex)

## 3. R2 launch parameters (checklist)
- C4, max-total-tokens 1,000,000, prefill chunk 4096, LOWM/Persistent/V3 OFF, mem 0.92, conc 4
- flock gpu.lock, port 30000, `SPEEDY_EXPECT_SHA` = engine HEAD; watchdog 30-min readiness rule

## 4. Test counts
- Repo tests: `PENDING` (baseline 12/12 `test_run_u2`)
- R3 smoke (r3-smoke.sh): `PENDING`
- Kernel smoke (verify-hp-image.sh): `PENDING`

## 5. Rollback
- Procedure: `docs/u2/reports/U2-R1-inventory-2026-12-15.md` (restore previous litellm.env backup,
  stop container, previous manifest state `historical_original` preserved)

## 6. Outstanding failures / deviations
- Build deviation: built from main notes checkout (review suggested separate worktree) - documented
- `PENDING`: any failures from verify/launch/smoke, else "none"
