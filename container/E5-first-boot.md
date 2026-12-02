# E5 first boot

Status: BLOCKED after two launch attempts.

- Engine SHA-12: `f9bf31ad1a73`
- Container name: `speedy-8001`
- Endpoint: `127.0.0.1:8001`
- Model: `/srv/llm-models/Qwen3.8-Flash-Next-NVFP4`
- First attempt: failed before model loading due to `--speculative-num-steps=15` not being in adaptive config candidate steps `[0, 1, 3, 7]`.
- Second attempt: aligned launcher, reached model weight construction and failed with CUDA OOM: attempted `102401835008` bytes (~95.37 GiB); GPU had 94.97 GiB, 88.85 GiB free and 6.12 GiB in use.
- Known torchcodec/torchaudio optional blocks were ignored; no checkpoint file/load-format mismatch was reached in the OOM case.
- Logs:
  - `/srv/llm-cache/speedy/f9bf31ad1a73/logs/server.log`
  - `/srv/llm-cache/speedy/f9bf31ad1a73/logs/server-attempt2.log`
  - `/srv/llm-cache/speedy/f9bf31ad1a73/logs/attempt2-tail.log`
