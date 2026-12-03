TASK: T024  STATUS: DONE
COMMITS: speedy-luni-sglang-rtx6000 main bb9997466df23bba0eee483e77a205c921302d9a docs/concept/nvfp4-datapath-donor.md
EVIDENCE: docs/concept/nvfp4-datapath-donor.md; donor tree /srv/community-repos/speedy-wt/A05 @611b671feb3
CHECKS: git diff HEAD^ HEAD --check -> PASS; private-index staged diff --check -> PASS; secret-pattern scan -> PASS; active-by-default column audit -> PASS (10 checkpoint rows, 25 load rows, 17 runtime rows, 8 summary rows); static source evidence review -> PASS; real tickets/GPU/server -> NOT USED
NUMBERS: no benchmark run; audit confirms 7.03 GiB decoded scale population, 26.82 GiB PLE host pinned, 2.36 GiB BF16 embed/lm_head, and 16,384-row large-M NVFP4 fallback chunks
OPEN / HYPOTHESIS: native NVFP4 prefill and native large-M embed/lm-head kernels remain significant follow-up work; CSF direct decode needs kernel/layout support. No push was attempted because the shared main push requires the operator/LUNI push gate. The repository has no /srv/luni-repos/luni-ai-operator/bin/alog or repo_index helper available, so provenance is recorded in this report and by the explicit commit/path list.
