#!/usr/bin/env bash
set -euo pipefail
source ~/.config/workstation-setup/credentials.env
: "${SPEEDY_ADMIN_KEY:?SPEEDY_ADMIN_KEY missing in credentials.env}"
ENGINE=/srv/community-repos/speedy-wt/next
SHA=$(git -C "$ENGINE" rev-parse --short=12 HEAD)
CACHE=/srv/llm-cache/speedy/$SHA
MODEL=/srv/llm-models/Qwen3.8-Flash-Next-NVFP4
NAME=speedy-8001
podman rm -f "$NAME" >/dev/null 2>&1 || true
mkdir -p "$CACHE"/{jit,flashinfer,triton,torch-ext,cuda,cute,nvfp4,tmp,cake,workspace,logs}
export PYTHONPATH="$CACHE/flashinfer-vt:/opt/sglang/python"
export TORCH_CUDA_ARCH_LIST=12.0
export CUDA_HOME=/usr/local/cuda CUDACXX=/usr/local/cuda/bin/nvcc
export FLASHINFER_WORKSPACE_BASE="$CACHE/workspace"
export SGLANG_JIT_CACHE_DIR="$CACHE/jit"
export TRITON_CACHE_DIR="$CACHE/triton"
export TORCH_EXTENSIONS_DIR="$CACHE/torch-ext"
export CUDA_CACHE_PATH="$CACHE/cuda"
export CUTE_DSL_CACHE_DIR="$CACHE/cute"
export SGLANG_NVFP4_CACHE_DIR="$CACHE/nvfp4"
export SGLANG_QSA_CAKE_PATH="$CACHE/cake"
export TMPDIR="$CACHE/tmp" TEMP="$CACHE/tmp" TMP="$CACHE/tmp"
export HF_HOME="$CACHE/huggingface" XDG_CACHE_HOME="$CACHE/xdg"
export DISPLAY_RESERVE_GB=7 GPU_MEMORY_GB=95.6
export FLASHINFER_GDN_WY_STRIDED_QKV=1 FLASHINFER_MOE_PACK_GROUPS=1
export LAB_KV_DTYPE=nvfp4 LAB_DRAFT_KV_DTYPE=fp8_e4m3 MAMBA_SLOTS=48
export SGLANG_ADAPTIVE_POLICY=confidence SGLANG_DRAFT_LOGITS_OUT=1
export SGLANG_MTP_EMBED_TABLE=1 SGLANG_NVFP4_DENSE_PREFILL_NATIVE_FP4=1
export SGLANG_ENABLE_METRICS=1
podman run --name "$NAME" -d --network host --security-opt label=disable \
  --device nvidia.com/gpu=GPU-780d3589-9811-40ec-db66-93a9146697f3 \
  -v "$ENGINE:/opt/sglang:ro" -v "$MODEL:$MODEL:ro" -v "$CACHE:/srv/llm-cache/speedy/$SHA:rw" \
  -e PYTHONPATH -e TORCH_CUDA_ARCH_LIST -e CUDA_HOME -e CUDACXX \
  -e FLASHINFER_WORKSPACE_BASE -e SGLANG_JIT_CACHE_DIR -e TRITON_CACHE_DIR \
  -e TORCH_EXTENSIONS_DIR -e CUDA_CACHE_PATH -e CUTE_DSL_CACHE_DIR \
  -e SGLANG_NVFP4_CACHE_DIR -e SGLANG_QSA_CAKE_PATH -e TMPDIR -e TEMP -e TMP \
  -e HF_HOME -e XDG_CACHE_HOME -e DISPLAY_RESERVE_GB -e GPU_MEMORY_GB \
  -e FLASHINFER_GDN_WY_STRIDED_QKV -e FLASHINFER_MOE_PACK_GROUPS \
  -e LAB_KV_DTYPE -e LAB_DRAFT_KV_DTYPE -e MAMBA_SLOTS \
  -e SGLANG_ADAPTIVE_POLICY -e SGLANG_DRAFT_LOGITS_OUT -e SGLANG_MTP_EMBED_TABLE \
  -e SGLANG_NVFP4_DENSE_PREFILL_NATIVE_FP4 -e SGLANG_ENABLE_METRICS \
  -e SPEEDY_ADMIN_KEY \
  localhost/speedy-sglang-base:latest bash -lc '
exec python -P -B /opt/sglang/server.py serve \
  --model-path /srv/llm-models/Qwen3.8-Flash-Next-NVFP4 \
  --load-format safetensors --served-model-name flash-next --host 127.0.0.1 --port 8001 --tp 1 \
  --dtype bfloat16 --quantization modelopt_fp4 --kv-cache-dtype nvfp4 \
  --speculative-draft-kv-cache-dtype fp8_e4m3 --mem-fraction-static 0.96 \
  --context-length 262144 --page-size 64 --max-running-requests 8 --sleep-on-idle \
  --chunked-prefill-size 8192 --mamba-radix-cache-strategy extra_buffer \
  --mamba-ssm-dtype bfloat16 --max-mamba-cache-size 48 --gdn-mtp-cache-mode none \
  --linear-attn-decode-backend flashinfer --linear-attn-prefill-backend flashinfer \
  --ple-offload-embedding --chat-template /srv/llm-models/Qwen3.8-Flash-Next-NVFP4/chat_template.jinja \
  --reasoning-parser qwen3 --tool-call-parser qwen3_coder \
  --default-chat-template-kwargs '\''{"enable_thinking":true,"preserve_thinking":true,"reasoning_effort":"medium"}'\'' \
  --speculative-algorithm NEXTN --speculative-num-steps 3 --speculative-eagle-topk 1 \
  --speculative-num-draft-tokens 4 --speculative-draft-model-quantization unquant \
  --speculative-draft-model-quantization modelopt_fp4 --watchdog-timeout 1800 \
  --speculative-token-map /opt/sglang/tokenmaps/public_49152.pt \
  --qwen4-exp-dense-fp8 shared_expert,attn,linear_attn,lm_head,mtp_dense \
  --enable-metrics --cuda-graph-bs-decode 1 2 3 4 5 6 7 8 \
  --chunked-prefill-size 8192 --speculative-use-rejection-sampling \
  --speculative-num-steps 15 --speculative-num-draft-tokens 16 \
  --mem-fraction-static 0.886778242678 --speculative-adaptive \
  --enable-request-time-stats-logging --decode-log-interval 10 \
  --admin-api-key="$SPEEDY_ADMIN_KEY"
'
printf '%s\n' "$NAME"
