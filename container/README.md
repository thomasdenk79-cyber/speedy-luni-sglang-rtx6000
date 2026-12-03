# Speedy SGLang container recipe

Design (binding: `docs/architecture-2026-12.md` section 4):

| Part | Where | Rebuilt when |
|---|---|---|
| Base image `localhost/speedy-sglang-base:<sha8>` | `Containerfile` + `lock.txt` + `engine-deps.txt` | pins or engine dependency list change |
| Engine source | worktree mounted **ro** at `/opt/sglang`, imported via `PYTHONPATH=/opt/sglang/python` | never (code edits are live) |
| Rust extensions (`sglang/srt/rust_extensions/_*.so`) | built **in place** in the worktree by `prebuild.sh` (tree mounted rw once) | engine `rust/` changes / new worktree |
| Caches | `/srv/llm-cache/speedy/<engine-sha12>/` | per engine SHA |

## Commands
```bash
container/build.sh [engine-tree]                 # base image, prints tag
container/prebuild.sh /srv/community-repos/speedy-wt/next
flock /srv/llm-cache/speedy/gpu.lock podman run --rm --security-opt label=disable \
  --device nvidia.com/gpu=GPU-780d3589-9811-40ec-db66-93a9146697f3 \
  -v /srv/community-repos/speedy-wt/next:/opt/sglang:ro localhost/speedy-sglang-base:latest \
  python -c "import sglang.srt.entrypoints.http_server"
```

## run.sh variables

| Variable | Default | Purpose |
|---|---|---|
| `SPEEDY_ENGINE` | `/srv/community-repos/speedy-wt/next` | Engine worktree mounted read-only at `/opt/sglang`. |
| `SPEEDY_MODEL` | `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local` | Model/checkpoint mounted read-only in the container. |
| `SPEEDY_MEM_FRACTION` | `0.92` | SGLang static-memory-fraction value passed to the server. |
| `SPEEDY_MAMBA_SLOTS` | `48` | Maximum Mamba cache size passed to the server. |
| `SPEEDY_DRAFT_QUANT_ARGS` | empty | Optional extra speculative-draft quantization arguments. |

## GPU lock rule

Serialize GPU work with `flock /srv/llm-cache/speedy/gpu.lock`. Stop the resident `speedy-8001` container with `podman rm -f speedy-8001` before taking the lock; never run JIT compilation or another GPU model job while it is resident.

## Verified 2026-12-02
- Base `docker.io/nvidia/cuda:13.0.2-devel-ubuntu24.04`, Python 3.12.3, Rust 1.92.0 (engine `rust/rust-toolchain.toml`).
- torch 2.13.0+cu130 sees RTX PRO 6000 cc (12,0); flashinfer 0.6.17; triton 3.7.1; server imports from `/opt/sglang`.
- Entry point refuses to start when Rust extensions are missing (exit 3) instead of building at start.

## Gotchas
- `pip` is absent in uv venvs: always `uv pip`.
- `--no-deps` editable installs leave SGLang's runtime dependencies out; `engine-deps.txt` installs them in the image.

## Concurrency variables
- `SPEEDY_MAX_RUNNING` (default 12) -> `--max-running-requests`.
- `SPEEDY_GRAPH_BS` (default `1 2 ... 12`) -> `--cuda-graph-bs-decode`; must cover every batch size up to `SPEEDY_MAX_RUNNING` for scaling measurements.
