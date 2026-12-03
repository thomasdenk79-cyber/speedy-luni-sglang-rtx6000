#!/usr/bin/env bash
set -euo pipefail
source ~/.config/workstation-setup/credentials.env
: "${SPEEDY_ADMIN_KEY:?SPEEDY_ADMIN_KEY missing in credentials.env}"
ENGINE=${SPEEDY_ENGINE:-/srv/community-repos/speedy-wt/next}
SHA=$(git -C "$ENGINE" rev-parse --short=12 HEAD)
CACHE=/srv/llm-cache/speedy/$SHA
MODEL=${SPEEDY_MODEL:-/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local}
NAME=${SPEEDY_NAME:-speedy-prod}
podman rm -f "$NAME" >/dev/null 2>&1 || true
mkdir -p "$CACHE"/{home,jit,flashinfer,triton,torch-ext,cuda,cute,nvfp4,tmp,cake,workspace,logs}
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
# never compile with full parallelism while the model is resident (oom lesson 2026-12-01)
export MAX_JOBS=2 FLASHINFER_NINJA_JOBS=2 CMAKE_BUILD_PARALLEL_LEVEL=2
export DISPLAY_RESERVE_GB=${DISPLAY_RESERVE_GB:-4.2} GPU_MEMORY_GB=95.6
export FLASHINFER_GDN_WY_STRIDED_QKV=1 FLASHINFER_MOE_PACK_GROUPS=1
export LAB_KV_DTYPE=nvfp4 LAB_DRAFT_KV_DTYPE=fp8_e4m3 MAMBA_SLOTS=48
export SGLANG_ADAPTIVE_POLICY=confidence SGLANG_DRAFT_LOGITS_OUT=1
export SGLANG_MTP_EMBED_TABLE=1 SGLANG_NVFP4_DENSE_PREFILL_NATIVE_FP4=1
export SGLANG_ENABLE_METRICS=1
# nvidia checkpoint: build the PLE table on meta and offload straight to pinned host (no 51 GB GPU detour)
export SGLANG_RND_PLE_META=1
# qualified donor arm (speedy-evidence-2026-11-27/q22-sidecar.json)
export SGLANG_QSA_NVFP4_DECODE=cake SGLANG_QSA_NVFP4_SCRATCH=bf16 SGLANG_DONOR_SM120_SWIGLU=1 SGLANG_FLASHINFER_MOE_FUSED_FINALIZE=0 SGLANG_LINEAR_ATTN_NVFP4=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True,pinned_max_round_threshold_mb:1024
podman run --name "$NAME" -d 9>&- --network host --security-opt label=disable \
  --device nvidia.com/gpu=GPU-780d3589-9811-40ec-db66-93a9146697f3 \
  -v "$ENGINE:/opt/sglang:ro" -v "$MODEL:$MODEL:ro" -v "$CACHE:/srv/llm-cache/speedy/$SHA:rw" \
  -e PYTHONPATH -e TORCH_CUDA_ARCH_LIST -e CUDA_HOME -e CUDACXX \
  -e FLASHINFER_WORKSPACE_BASE -e SGLANG_JIT_CACHE_DIR -e TRITON_CACHE_DIR \
  -e TORCH_EXTENSIONS_DIR -e CUDA_CACHE_PATH -e CUTE_DSL_CACHE_DIR \
  -e SGLANG_NVFP4_CACHE_DIR -e SGLANG_QSA_CAKE_PATH -e TMPDIR -e TEMP -e TMP \
  -e HF_HOME -e XDG_CACHE_HOME -e HOME=$CACHE/home -e MAX_JOBS -e FLASHINFER_NINJA_JOBS -e CMAKE_BUILD_PARALLEL_LEVEL -e DISPLAY_RESERVE_GB -e GPU_MEMORY_GB \
  -e FLASHINFER_GDN_WY_STRIDED_QKV -e FLASHINFER_MOE_PACK_GROUPS \
  -e LAB_KV_DTYPE -e LAB_DRAFT_KV_DTYPE -e MAMBA_SLOTS \
  -e SGLANG_ADAPTIVE_POLICY -e SGLANG_DRAFT_LOGITS_OUT -e SGLANG_MTP_EMBED_TABLE \
  -e SGLANG_NVFP4_DENSE_PREFILL_NATIVE_FP4 -e SGLANG_ENABLE_METRICS -e SGLANG_RND_PLE_META -e SGLANG_QSA_NVFP4_DECODE -e SGLANG_QSA_NVFP4_SCRATCH -e SGLANG_DONOR_SM120_SWIGLU -e SGLANG_FLASHINFER_MOE_FUSED_FINALIZE -e SGLANG_LINEAR_ATTN_NVFP4 -e PYTORCH_CUDA_ALLOC_CONF \
  -e SPEEDY_ADMIN_KEY -e SPEEDY_API_KEY \
  -e SPEEDY_SERVED_NAME=${SPEEDY_SERVED_NAME:-qwen3.8-flash-next} -e SPEEDY_HOST=${SPEEDY_HOST:-127.0.0.1} -e SPEEDY_PORT=${SPEEDY_PORT:-30000} -e SPEEDY_MAX_RUNNING=${SPEEDY_MAX_RUNNING:-12} -e SPEEDY_GRAPH_BS="${SPEEDY_GRAPH_BS:-1 2 3 4 5 6 7 8 9 10 11 12}" -e SPEEDY_MODEL_PATH=$MODEL -e SPEEDY_MEM_FRACTION=${SPEEDY_MEM_FRACTION:-0.92} -e SPEEDY_MAMBA_SLOTS=${SPEEDY_MAMBA_SLOTS:-48} -e SPEEDY_DRAFT_QUANT_ARGS="${SPEEDY_DRAFT_QUANT_ARGS-}" localhost/speedy-sglang-base:latest bash -lc '
exec python -P -B /opt/sglang/server.py serve \
  --model-path $SPEEDY_MODEL_PATH \
  --load-format safetensors --language-model-only --served-model-name $SPEEDY_SERVED_NAME --host $SPEEDY_HOST --port $SPEEDY_PORT --tp 1 \
  --dtype bfloat16 --quantization modelopt_fp4 --kv-cache-dtype nvfp4 \
  --speculative-draft-kv-cache-dtype fp8_e4m3 --mem-fraction-static 0.96 \
  --context-length 262144 --page-size 64 --max-running-requests $SPEEDY_MAX_RUNNING --sleep-on-idle \
  --chunked-prefill-size 8192 --mamba-radix-cache-strategy extra_buffer \
  --mamba-ssm-dtype bfloat16 --max-mamba-cache-size $SPEEDY_MAMBA_SLOTS --gdn-mtp-cache-mode none \
  --linear-attn-decode-backend flashinfer --linear-attn-prefill-backend flashinfer \
  --ple-offload-embedding --chat-template $SPEEDY_MODEL_PATH/chat_template.jinja \
  --reasoning-parser qwen3 --tool-call-parser qwen3_coder \
  --default-chat-template-kwargs '\''{"enable_thinking":true,"preserve_thinking":true,"reasoning_effort":"medium"}'\'' \
  --speculative-algorithm NEXTN --speculative-num-steps 3 --speculative-eagle-topk 1 \
  --speculative-num-draft-tokens 4 $SPEEDY_DRAFT_QUANT_ARGS --watchdog-timeout 1800 \
  --speculative-token-map /opt/sglang/tokenmaps/public_49152.pt \
  --qwen4-exp-dense-fp8 shared_expert,attn,linear_attn,lm_head,mtp_dense \
  --enable-metrics --cuda-graph-bs-decode $SPEEDY_GRAPH_BS \
  --chunked-prefill-size 8192 --speculative-use-rejection-sampling \
  --speculative-num-steps 15 --speculative-num-draft-tokens 16 \
  --mem-fraction-static $SPEEDY_MEM_FRACTION --speculative-adaptive \
  --speculative-adaptive-config /opt/sglang/adaptive/w16_c4.json \
  --enable-request-time-stats-logging --decode-log-interval 10 \
  --admin-api-key="$SPEEDY_ADMIN_KEY" ${SPEEDY_API_KEY:+--api-key="$SPEEDY_API_KEY"}
'
printf '%s\n' "$NAME"
