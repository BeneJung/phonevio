import sys, numpy as np
from pathlib import Path
sys.path.insert(0,'scripts')
from eval_own_vio import _reference
run=Path(sys.argv[1]); tr,pr=_reference(run); a0,a1=float(sys.argv[3]),float(sys.argv[4])
for f in sys.argv[2].split(','):
    d=np.loadtxt(f,ndmin=2); t=d[:,0]*1e-9; p=d[:,1:4]; t0=t[0]
    q=np.stack([np.interp(t,tr,pr[:,k]) for k in range(3)],axis=1)
    out=[]
    for a in np.arange(a0,a1,1.0):
        i=np.searchsorted(t-t0,a); j=np.searchsorted(t-t0,a+1.0)
        if j>=len(t): break
        out.append('%.0f:%.2f/%.2f'%(a,np.linalg.norm(p[j]-p[i]),np.linalg.norm(q[j]-q[i])))
    print(f.split('/')[-2],'moved in 1 s, ours/reference [m]:\n  ',' '.join(out))
