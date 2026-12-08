import json,gzip,glob,collections,sys
R={}
for arm in ('a05','rc2'):
    t=json.load(gzip.open(glob.glob(f'/tmp/opencode/p09/{arm}/*.gz')[0]))
    ev=[e for e in t['traceEvents'] if e.get('ph')=='X' and e.get('cat') in('kernel','gpu_memcpy','gpu_memset')]
    gl=[e for e in t['traceEvents'] if e.get('ph')=='X' and 'cudaGraphLaunch' in e.get('name','')]
    c=collections.defaultdict(lambda:[0,0.0])
    for e in ev: c[e['name'][:90]][0]+=1; c[e['name'][:90]][1]+=e['dur']
    t0=min(e['ts'] for e in ev); t1=max(e['ts']+e['dur'] for e in ev)
    R[arm]=dict(c=c,busy=sum(e['dur'] for e in ev),span=t1-t0,graphs=len(gl),n=len(ev))
    print(arm,'kernels',len(ev),'busy ms %.1f span ms %.1f util %.2f graphLaunch %d'%(R[arm]['busy']/1e3,R[arm]['span']/1e3,R[arm]['busy']/R[arm]['span'],len(gl)))
a,b=R['a05']['c'],R['rc2']['c']
rows=[(b.get(k,[0,0])[1]-a.get(k,[0,0])[1],k) for k in set(a)|set(b)]
rows.sort()
print('\n--- RC2 slower (ms over 60 steps, countA countB)')
for d,k in rows[::-1][:22]: print('%+7.1f %6d %6d %s'%(d/1e3,a.get(k,[0])[0],b.get(k,[0])[0],k))
print('\n--- RC2 faster')
for d,k in rows[:10]: print('%+7.1f %6d %6d %s'%(d/1e3,a.get(k,[0])[0],b.get(k,[0])[0],k))
