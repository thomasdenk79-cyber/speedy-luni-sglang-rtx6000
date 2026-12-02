# Speedy SGLang CPU build recipe

- Engine source: `/srv/community-repos/speedy-wt/next` mounted read-only at `/opt/sglang`.
- Base: verified `nvidia/cuda:13.0.2-devel-ubuntu24.04` (CUDA 13.0, compatible with cu130 wheels).
- Runtime: Python 3.12.3 via uv.
- Tag: `localhost/speedy-sglang:<engine-sha12>-<lock-sha8>`.
- Build: `container/build.sh`.
- The entrypoint guard installs `/opt/sglang/python` editable with `--no-deps`.
- Blocked smoke on 2026-12-02: the editable entrypoint currently fails because Rust/cargo is absent in the CUDA base image.
