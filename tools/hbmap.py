#!/usr/bin/env python3
import argparse, collections, re, subprocess

P=argparse.ArgumentParser()
P.add_argument('--repo',required=True)
P.add_argument('--output',required=True)
args=P.parse_args()
R=args.repo

def git(*a, check=True):
    p=subprocess.run(['git','-C',R,*a],text=True,capture_output=True)
    if check and p.returncode: return ''
    return p.stdout

B=git('merge-base','donor/flash-next-fast','upstream/main').strip()

def commits(spec):
    return [x for x in git('rev-list','--reverse','--no-merges',spec).splitlines() if x]

def touched_and_stats(sha):
    num=git('show','--format=','--numstat',sha).splitlines()
    ins=dele=0; files=[]
    for line in num:
        p=line.split('\t')
        if len(p)!=3: continue
        files.append(p[2])
        if p[0].isdigit(): ins+=int(p[0])
        if p[1].isdigit(): dele+=int(p[1])
    return files,ins,dele

def meta(sha):
    h,d,sub=git('show','-s','--format=%H\t%ad\t%s','--date=short',sha).strip().split('\t',2)
    files,ins,de=touched_and_stats(h)
    return h,d,sub,files,ins,de

def family(sub,files):
    x=(sub+' '+' '.join(files)).lower()
    if ('qwen4_exp' in x or 'qwen4exp' in x or 'qwen 3.8' in x or 'qwen3.8' in x or 'flash next' in x or 'flash-next' in x): return 'model-qwen4exp'
    if 'adaptive' in x or 'lr u' in x or 'draft_lru' in x: return 'adaptive-draft'
    if 'qsa' in x or 'qwen_sparse' in x or 'compressed qsa' in x: return 'qsa-attention'
    if any(k in x for k in ('mtp','speculative','ngram_chain','n gram','eagle','draft','nextn')): return 'mtp-spec-decode'
    if any(k in x for k in ('swiglu','moe','cutlass','nvfp4_moe','routed scaling')): return 'moe-kernels'
    if 'gemv' in x or 'w8a16' in x or 'w4a16' in x: return 'gemv-dense'
    if 'hyperconnection' in x or ' hc_' in x or '/hc_' in x or 'hc combine' in x or 'hc mix' in x: return 'hyperconnection'
    if any(k in x for k in ('gdn','mamba','delta rule','deltanet','linear attn','linear_attn')): return 'gdn-linear-attn'
    if 'ple' in x or 'ngram embedding' in x: return 'ple'
    if any(k in x for k in ('startup','boot','weight shard','bytecode','prepin','load','loader','h2d')): return 'loader-startup'
    if any(k in x for k in ('flashinfer','overlay','cake','dsl object cache')): return 'flashinfer-overlay'
    if 'cuda graph' in x or 'cuda_graph' in x: return 'cuda-graph'
    if any(k in x for k in ('scheduler','admission','lifecycle','request')): return 'scheduler'
    if any(k in x for k in ('server_args','serve-','launch','config','argv','serve_fast','serve-local')): return 'config-launch'
    if any(k in x for k in ('doc','readme','guide','modifications','benchmark','result','qualif')): return 'docs-bench'
    return 'other'

def symbols(sha):
    out=set()
    patch=git('show','--format=','--find-renames',sha)
    for line in patch.splitlines():
        if not line.startswith('+') or line.startswith('+++'): continue
        m=re.search(r'\b(?:class|def)\s+([A-Za-z_]\w*)',line)
        if m: out.add(m.group(1))
    return out

def equivalent(sha,sub,files,fam):
    found=False
    syms=symbols(sha)
    for sym in list(syms)[:30]:
        if git('grep','-l',sym,'upstream/main','--','*.py','*.cu','*.h','*.cpp','*.cc'):
            found=True; break
    same=[f for f in files if git('cat-file','-e','upstream/main:'+f,check=False)]
    log=git('log','--format=%h %s',B+'..upstream/main','--',*files[:30]) if files else ''
    if fam=='model-qwen4exp':
        dm=(git('diff','--stat',B+'..'+sha,'--','python/sglang/srt/models/qwen4_exp.py'))
        if found and log: return 'yes'
        if found or same: return 'partial'
        return 'no'
    if found and log: return 'yes'
    if found or (same and log): return 'partial'
    if same: return 'partial'
    return 'no'


donor=commits('e7e78940168..donor/flash-next-fast')
own=commits('origin/archive/donor/flash-next-fast..origin/feat/A0-donor-refresh')
rows=[]
for sha in donor:
    h,d,sub,files,ins,de=meta(sha); fam=family(sub,files); eq=equivalent(h,sub,files,fam)
    rows.append(dict(sha=h[:12],date=d,subject=sub,files=files,ins=ins,de=de,fam=fam,eq=eq,kind=''))
for sha in own:
    h,d,sub,files,ins,de=meta(sha); fam=family(sub,files); eq=equivalent(h,sub,files,fam)
    rows.append(dict(sha=h[:12],date=d,subject=sub,files=files,ins=ins,de=de,fam=fam,eq=eq,kind='OWN'))

families=list(dict.fromkeys(['model-qwen4exp','qsa-attention','mtp-spec-decode','adaptive-draft','moe-kernels','gemv-dense','hyperconnection','gdn-linear-attn','ple','loader-startup','flashinfer-overlay','cuda-graph','scheduler','config-launch','docs-bench','other']))
eff={'model-qwen4exp':'L','qsa-attention':'L','mtp-spec-decode':'L','adaptive-draft':'L','moe-kernels':'L','gemv-dense':'M','hyperconnection':'L','gdn-linear-attn':'L','ple':'L','loader-startup':'M','flashinfer-overlay':'L','cuda-graph':'M','scheduler':'M','config-launch':'S','docs-bench':'S','other':'M'}
speed={'model-qwen4exp':'high','qsa-attention':'high','mtp-spec-decode':'high','adaptive-draft':'high','moe-kernels':'high','gemv-dense':'high','hyperconnection':'high','gdn-linear-attn':'high','ple':'high','loader-startup':'med','flashinfer-overlay':'high','cuda-graph':'high','scheduler':'high','config-launch':'med','docs-bench':'low','other':'low'}

lines=[]
lines += ['# HyperBoost family map','', 'Generated against actual fetched refs; upstream equivalent checks use upstream/main today.', '', '## Contents','- [Family summary](#family-summary)','- [HyperBoost donor commits](#hyperboost-donor-commits)','- [Own A0 refresh commits](#own-a0-refresh-commits)','- [Qwen4Exp model comparison](#qwen4exp-model-comparison)','- [Track T2 proposed port order](#track-t2-proposed-port-order)','- [Top 10 riskiest conflicts](#top-10-riskiest-conflicts)','', '## Family summary','', '| Family | Commits | Added | Deleted | +/- lines | Upstream equivalent (yes/partial/no) | Effort | Speed relevance |','|---|---:|---:|---:|---:|---|---|---|']
for fam in families:
    rr=[r for r in rows if r['fam']==fam and r['kind']!='OWN']
    if not rr: continue
    ins=sum(r['ins'] for r in rr); de=sum(r['de'] for r in rr)
    yes=sum(r['eq']=='yes' for r in rr); pa=sum(r['eq']=='partial' for r in rr); no=sum(r['eq']=='no' for r in rr)
    lines.append(f"| {fam} | {len(rr)} | {ins} | {de} | {ins-de:+d} | {yes}/{pa}/{no} | {eff[fam]} | {speed[fam]} |")

lines += ['', '## HyperBoost donor commits','', f'B: `{B}` ({git("show","-s","--format=%ad","--date=short",B).strip()})', f'Actual non-merge donor delta: **{len(donor)} commits** (174 is the actual fetched count; it differs from the original 173 estimate).', '', '| SHA | Date | Subject | Family | +/- lines | Touched files | Upstream equivalent |','|---|---|---|---|---:|---|---|']
for r in rows:
    if r['kind']=='OWN': continue
    files='<br>'.join(r['files'])
    lines.append(f"| `{r['sha']}` | {r['date']} | {r['subject'].replace('|','\\|')} | {r['fam']} | +{r['ins']}/-{r['de']} | {files.replace('|','\\|')} | {r['eq']} |")

lines += ['', '## Own A0 refresh commits','', f'Range: `origin/archive/donor/flash-next-fast..origin/feat/A0-donor-refresh` ({len(own)} commits)', '', '| SHA | Date | Subject | Family | +/- lines | Touched files | Upstream equivalent |','|---|---|---|---|---:|---|---|']
for r in rows:
    if r['kind']!='OWN': continue
    files='<br>'.join(r['files'])
    lines.append(f"| `{r['sha']}` | {r['date']} | **OWN** {r['subject'].replace('|','\\|')} | {r['fam']} | +{r['ins']}/-{r['de']} | {files.replace('|','\\|')} | {r['eq']} |")


def classes(ref, path):
    text=git('show',ref+':'+path,check=False)
    return sorted(set(re.findall(r'^class\s+(\w+)',text,re.M)))
dc=classes('donor/flash-next-fast','python/sglang/srt/models/qwen4_exp.py')
uc=classes('upstream/main','python/sglang/srt/models/qwen4_exp.py')
dm=classes('donor/flash-next-fast','python/sglang/srt/models/qwen4_exp_mtp.py') if git('cat-file','-e','donor/flash-next-fast:python/sglang/srt/models/qwen4_exp_mtp.py',check=False) else []
um=classes('upstream/main','python/sglang/srt/models/qwen4_exp_mtp.py')
lines += ['', '## Qwen4Exp model comparison','', '| Location | Classes/features |','|---|---|', f"| Donor `python/sglang/srt/models/qwen4_exp.py` | {', '.join(dc)} |", f"| Upstream same file | {', '.join(uc)} |", f"| Both | {', '.join(sorted(set(dc)&set(uc)))} |", f"| Donor-only | {', '.join(sorted(set(dc)-set(uc)))} |", f"| Upstream-only | {', '.join(sorted(set(uc)-set(dc)))} |", f"| Donor MTP classes | {', '.join(dm)} |", f"| Upstream MTP classes | {', '.join(um)} |", '']

lines += ['## Track T2 proposed port order','', 'Start with the T1 speed baseline, then improve or stabilize the remaining families:', '', '1. `model-qwen4exp` and PLE/model registration — establish Qwen3.8 Flash-Next semantics.', '2. `qsa-attention` plus QSA CUDA metadata/graphs — compressed decode correctness and hot path.', '3. `mtp-spec-decode` / `adaptive-draft` — preserve MTP and draft acceptance behavior.', '4. `moe-kernels` / `gemv-dense` — SM120 NVFP4 dense/MoE and W8A16 decode baseline.', '5. `gdn-linear-attn` and `hyperconnection` — state recovery, GDN kernels, fused side streams.', '6. `flashinfer-overlay` / latest FlashInfer — only after native model/spec/QSA APIs are stable.', '7. `cuda-graph` and `scheduler` — host/graph overlap, then admission policy.', '8. `loader-startup` and `config-launch` — startup switches and cache replay.', '9. `ple` — portability, RAM, and HiCache only after model baseline is stable.', '10. `docs-bench` and `other` — evidence and isolated cleanup.', '', 'Apply each family alone or with same-file families; gate it against T1 with C1/C4/C8 ABBA before the next family.', '', '## Top 10 riskiest conflicts','', '1. Qwen4Exp model implementation: donor-only PLE/linear/attention classes versus upstream evolved APIs.', '2. QSA backend and pending-ring metadata: shared graph/verify layout has changed upstream.', '3. MTP/EAGLE worker V2: draft context, rejection, and CUDA-graph lifecycle are highly coupled.', '4. Adaptive draft policy: custom runtime state and enums may overlap upstream speculative APIs.', '5. NVFP4/MoE CUTLASS and runner plumbing: SM120 shape, scale, and fallback semantics.', '6. GDN linear-attention state recovery: upstream GDN backends plus donor WY/kernel extensions.', '7. FlashInfer overlay: binary/API overlay conflicts with current upstream and FlashInfer packages.', '8. PLE pinned/deferred loading: weight staging, TP, and host-RAM ownership changed across upstream.', '9. CUDA graph + scratch lifetime: QSA, MTP, and Cake buffers share allocator assumptions.', '10. Scheduler/admission + HiCache: request lifecycle, Mamba/QSA slot ordering, and host bounce I/O.', '']
open(args.output,'w').write('\n'.join(lines))
