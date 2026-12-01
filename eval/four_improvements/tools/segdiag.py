import sys, numpy as np
from pathlib import Path
sys.path.insert(0,'scripts')
from eval_own_vio import _reference
from phone2vio.evaluate import umeyama
run=Path(sys.argv[1]); ref=_reference(run); tr,pr=ref
cuts=[float(x) for x in sys.argv[3].split(',')] if len(sys.argv)>3 else []
for f in sys.argv[2].split(','):
    d=np.loadtxt(f,ndmin=2); t=d[:,0]*1e-9; p=d[:,1:4]
    m=(t>=tr[0])&(t<=tr[-1]); t=t[m]; p=p[m]
    q=np.stack([np.interp(t,tr,pr[:,k]) for k in range(3)],axis=1)
    s,R,tt=umeyama(p,q,False); e=np.linalg.norm(p@(s*R).T+tt-q,axis=1)
    print(f.split('/')[-2], 'rigid %.1f cm'%(100*np.sqrt((e**2).mean())))
    t0=t[0]
    print('  error per 5 s [cm]:',' '.join('%.0f'%(100*np.sqrt((e[(t-t0>=a)&(t-t0<a+5)]**2).mean())) for a in np.arange(0,t[-1]-t0,5)))
    # local: 2-s displacement ratio and per-piece alignment
    b=[0]+cuts+[t[-1]-t0+1]
    for a,c in zip(b[:-1],b[1:]):
        k=(t-t0>=a)&(t-t0<c)
        if k.sum()<10: continue
        s1,R1,t1=umeyama(p[k],q[k],True); e1=np.linalg.norm(p[k]@(s1*R1).T+t1-q[k],axis=1)
        s0,R0,t00=umeyama(p[k],q[k],False); e0=np.linalg.norm(p[k]@(s0*R0).T+t00-q[k],axis=1)
        print('  piece %.1f-%.1f s: on its own rigid %.1f cm, with free size %.1f cm (size x %.3f)'%(a,c,100*np.sqrt((e0**2).mean()),100*np.sqrt((e1**2).mean()),s1))
    # jump at cuts: displacement across cut vs reference
    for c in cuts:
        i=np.searchsorted(t-t0,c-0.5); j=np.searchsorted(t-t0,c+1.0)
        print('  across %.1f s: moved %.2f m, reference %.2f m, difference vector %.2f m'%(c,np.linalg.norm(p[j]-p[i]),np.linalg.norm(q[j]-q[i]),np.linalg.norm((p[j]-p[i])@R.T-(q[j]-q[i]))))
