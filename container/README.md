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

## Verified 2026-12-02
- Base `docker.io/nvidia/cuda:13.0.2-devel-ubuntu24.04`, Python 3.12.3, Rust 1.92.0 (engine `rust/rust-toolchain.toml`).
- torch 2.13.0+cu130 sees RTX PRO 6000 cc (12,0); flashinfer 0.6.17; triton 3.7.1; server imports from `/opt/sglang`.
- Entry point refuses to start when Rust extensions are missing (exit 3) instead of building at start.

## Gotchas
- `pip` is absent in uv venvs: always `uv pip`.
- `--no-deps` editable installs leave SGLang's runtime dependencies out; `engine-deps.txt` installs them in the image.
