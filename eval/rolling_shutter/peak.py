import glob,re,collections,numpy as np,os,sys
d=os.path.dirname(os.path.abspath(__file__))
data=collections.defaultdict(dict)   # (rec,inj,seed) -> {r: count}
for f in glob.glob(d+'/*.cnt'):
    m=re.match(r'(.*)_i(-?\d+)_r(-?\d+)_s(\d+)\.cnt',os.path.basename(f))
    v=open(f).read().split()
    if m and v: data[(m[1],int(m[2]),int(m[4]))][int(m[3])]=float(v[0])
def peak(c):
    r=np.array(sorted(c)); y=np.array([c[x] for x in r])
    # parabola through the points within 12 % of the highest count
    k=y>=0.88*y.max()
    if k.sum()<4: return float('nan')
    a,b,_=np.polyfit(r[k],y[k],2)
    return -b/(2*a) if a<0 else float('nan')
recs=sorted({k[0] for k in data})
dev={'76f5cdbb01':'SE (3rd gen)','9559250e9a':'17 Pro','1b44435d50':'17 Pro','74f9907916':'17 Pro','77140aa721':'17 Pro','5027634d8d':'17 Pro','c4f26ee668':'17 Pro'}
for rec in recs:
    for inj in sorted({k[1] for k in data if k[0]==rec}):
        ps=[peak(data[(rec,inj,s)]) for s in range(3) if (rec,inj,s) in data and len(data[(rec,inj,s)])>=10]
        if not ps: continue
        mean=collections.defaultdict(float)
        for s in range(3):
            for r,c in data.get((rec,inj,s),{}).items(): mean[r]+=c/3
        top=max(mean.values())
        print('%s %-12s injected %+3d ms: peak %s -> mean %+.1f ms (spread %.1f); counts relative to the best: %s'%(rec,dev.get(rec,'?'),inj,' '.join('%+.1f'%p for p in ps),np.nanmean(ps),np.nanstd(ps),' '.join('%d:%.0f'%(r,100*mean[r]/top) for r in sorted(mean) if r in (-40,-20,-10,0,10,20,30,40,50))))
