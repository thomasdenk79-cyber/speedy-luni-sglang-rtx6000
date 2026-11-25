#!/usr/bin/env bash
# U00 launch replay — captured from live PID during the P0.2c screen on :8001.
# Only true secret values (admin-api-key, torch-key, ...) are redacted; owner supplies them.
# Documentation/replay only — does not start or stop a server.
set -euo pipefail
cd '/tmp/opencode/sglang-donor-nvfp4-run'

export CUDACXX='/opt/cuda/bin/nvcc'
export CUDA_CACHE_PATH='/home/z000g9hu/.cache/flash-next-fast/normal/cuda'
export CUDA_HOME='/opt/cuda'
export DISPLAY_RESERVE_GB='7'
export FLASHINFER_GDN_WY_STRIDED_QKV='1'
export FLASHINFER_MOE_PACK_GROUPS='1'
export FLASHINFER_WORKSPACE_BASE='/home/z000g9hu/.cache/flash-next-fast/normal/workspace'
export FLASH_NEXT_HICACHE_GB='0'
export GPU_MEMORY_GB='95.6'
export LAB_DRAFT_KV_DTYPE='fp8_e4m3'
export LAB_KV_DTYPE='nvfp4'
export MAMBA_SLOTS='48'
export PYTHONPATH='/tmp/opencode/sglang-donor-nvfp4-run/flashinfer-vt:/tmp/opencode/sglang-donor-nvfp4-run/python'
export SGLANG_ADAPTIVE_POLICY='confidence'
export SGLANG_DONOR_DRAFT_LRU='0'
export SGLANG_DRAFT_LOGITS_OUT='1'
export SGLANG_JIT_CACHE_DIR='/home/z000g9hu/.cache/flash-next-fast/normal/jit'
export SGLANG_MTP_EMBED_TABLE='1'
export SGLANG_NVFP4_CACHE_DIR='/home/z000g9hu/.cache/flash-next-fast/normal/nvfp4'
export SGLANG_NVFP4_DENSE_PREFILL_NATIVE_FP4='1'
export SGLANG_OEA_CTL_FILE='/home/z000g9hu/.cache/flash-next-fast/normal/oea/flash-next.ctl'
export SGLANG_QSA_CAKE_PATH='/tmp/opencode/cake-qsa-sm120'
export TEMP='/home/z000g9hu/.cache/flash-next-fast/normal/tmp'
export TMP='/home/z000g9hu/.cache/flash-next-fast/normal/tmp'
export TMPDIR='/home/z000g9hu/.cache/flash-next-fast/normal/tmp'
export TORCH_CUDA_ARCH_LIST='12.0'
export TORCH_EXTENSIONS_DIR='/home/z000g9hu/.cache/flash-next-fast/normal/extensions'
export TRITON_CACHE_DIR='/home/z000g9hu/.cache/flash-next-fast/normal/triton'

# export SGLANG_ADMIN_API_KEY="<owner-supplied>"  # REDACTED in capture
# export SGLANG_TORCH_KEY="<owner-supplied>"      # REDACTED in capture

exec /srv/community-repos/sglang-rtxpro6000/.venv/bin/python -P -B /tmp/opencode/sglang-donor-nvfp4-run/server.py serve --model-path /srv/llm-models/Qwen3.8-Flash-Next-NVFP4 --load-format safetensors --served-model-name flash-next --host 127.0.0.1 --port 8001 --tp 1 --dtype bfloat16 --quantization modelopt_fp4 --kv-cache-dtype nvfp4 --speculative-draft-kv-cache-dtype fp8_e4m3 --mem-fraction-static 0.96 --context-length 262144 --page-size 64 --max-running-requests 4 --sleep-on-idle --chunked-prefill-size 8192 --mamba-radix-cache-strategy extra_buffer --mamba-ssm-dtype bfloat16 --max-mamba-cache-size 48 --gdn-mtp-cache-mode none --linear-attn-decode-backend flashinfer --linear-attn-prefill-backend flashinfer --ple-offload-embedding --chat-template /srv/llm-models/Qwen3.8-Flash-Next-NVFP4/chat_template.jinja --reasoning-parser qwen3 --tool-call-parser qwen3_coder --default-chat-template-kwargs '{"enable_thinking":true,"preserve_thinking":true,"reasoning_effort":"medium"}' --speculative-algorithm NEXTN --speculative-num-steps 3 --speculative-eagle-topk 1 --speculative-num-draft-tokens 4 --speculative-draft-model-quantization unquant --watchdog-timeout 1800 --speculative-token-map tokenmaps/public_49152.pt --qwen4-exp-dense-fp8 shared_expert,attn,linear_attn,lm_head,mtp_dense --speculative-draft-model-quantization modelopt_fp4 --enable-metrics --max-running-requests 8 --cuda-graph-bs-decode 1 2 3 4 5 6 7 8 --chunked-prefill-size 8192 --speculative-use-rejection-sampling --speculative-num-steps 15 --speculative-num-draft-tokens 16 --mem-fraction-static 0.886778242678 --speculative-adaptive --speculative-adaptive-config /tmp/opencode/sglang-donor-lru/adaptive/w16_c4.json --enable-request-time-stats-logging --decode-log-interval 10 '--admin-api-key=<REDACTED>'
