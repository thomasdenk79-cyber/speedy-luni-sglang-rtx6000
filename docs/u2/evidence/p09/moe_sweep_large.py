import torch,sys,json
from flashinfer.fused_moe import cutlass_fused_moe
from flashinfer.fused_moe.core import ActivationType
torch.manual_seed(0); dev='cuda'
E,K,I,TOP=512,2560,640,10
u8=lambda *s: torch.randint(0,255,s,dtype=torch.uint8,device=dev)
w13=u8(E,2*I,K//2).view(torch.long); w2=u8(E,K,I//2).view(torch.long)
f8=lambda *s:(torch.rand(s,device=dev)*0.5+0.5).to(torch.float8_e4m3fn)
qs=[torch.tensor(1.0,device=dev),f8(E,2*I,K//16).view(torch.int32),torch.full((E,),1e-3,device=dev),
    torch.tensor(1.0,device=dev),f8(E,K,I//16).view(torch.int32),torch.full((E,),1e-3,device=dev)]
flush=torch.empty(256<<20,dtype=torch.uint8,device=dev)
def run(M,ids,iters=20):
    x=torch.randn(M,K,dtype=torch.bfloat16,device=dev)
    sel=torch.stack([torch.randperm(E,device=dev)[:TOP] for _ in range(M)]).int(); sc=torch.full((M,TOP),0.1,device=dev)
    out=torch.empty(M,K,dtype=torch.bfloat16,device=dev)
    f=lambda: cutlass_fused_moe(input=x,token_selected_experts=sel,token_final_scales=sc,fc1_expert_weights=w13,fc2_expert_weights=w2,
        output_dtype=torch.bfloat16,quant_scales=qs,output=out,activation_type=ActivationType.Swiglu,profile_ids=ids)
    f(); torch.cuda.synchronize()
    g=torch.cuda.CUDAGraph(); s=torch.cuda.Stream()
    with torch.cuda.stream(s):
        f(); 
        with torch.cuda.graph(g): flush.zero_(); f()
        gf=torch.cuda.CUDAGraph()
        with torch.cuda.graph(gf): flush.zero_()
    torch.cuda.synchronize()
    def t(gr):
        a=torch.cuda.Event(True);b=torch.cuda.Event(True); gr.replay(); a.record()
        for _ in range(iters): gr.replay()
        b.record(); torch.cuda.synchronize(); return a.elapsed_time(b)*1e3/iters
    return t(g)-t(gf)
# discover counts
run(1,None)
from flashinfer.fused_moe import core
r=list(core.MoERunner.runner_dict.values())[0] if hasattr(core,'MoERunner') else None

import gc
R=None
for o in gc.get_objects():
    try:
        if isinstance(o,type) and o.__name__=='MoERunner' and getattr(o,'runner_dict',None): R=list(o.runner_dict.values())[0]
    except Exception: pass
n1=R.get_gemm1_tactic_count(); n2=R.get_gemm2_tactic_count(); print('counts',n1,n2,flush=True)
res={}
base=None
for M in [256,2048]:
    for g2 in range(n1,n1+n2):
        try: res[(M,'g2',g2)]=run(M,[13,g2])
        except Exception as e: res[(M,'g2',g2)]=None
    for g1 in range(n1):
        try: res[(M,'g1',g1)]=run(M,[g1,29])
        except Exception as e: res[(M,'g1',g1)]=None
    for st in ('g1','g2'):
        v=sorted((t,k[2]) for k,t in res.items() if k[0]==M and k[1]==st and t)
        print(M,st,'default',round(res.get((M,st,13 if st=='g1' else 29)) or -1,1),'best',[(round(t,1),i) for t,i in v[:4]],flush=True)
json.dump({str(k):v for k,v in res.items()},open(sys.argv[1].replace('.json','-large.json'),'w'))
