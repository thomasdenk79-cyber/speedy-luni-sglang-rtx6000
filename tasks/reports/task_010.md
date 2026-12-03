TASK: T010  STATUS: DONE
COMMITS: speedy-sglang feat/A0.5-fp4local 611b671feb3 (plus judge fixes e2dd8166df2..)
EVIDENCE: /srv/llm-cache/speedy/611b671feb3a/logs/boot7.log
CHECKS: pyflakes clean; health ready; 20/20 correct; no Traceback
NUMBERS: C1 1500-token generation 211.5 tok/s (not a benchmark); KV 971,904 NVFP4 tokens @ mem 0.95, 24 Mamba slots; PLE host table 25.6 GB packed NVFP4; host RAM 43 GB used; accept len 1.6-4.0; Cake decode active (scratch=bf16)
OPEN / HYPOTHESIS: KV below 1.2 M floor (T011); acceptance and C1 below donor history (T012, T013, T015). Server left running on 127.0.0.1:8001.
