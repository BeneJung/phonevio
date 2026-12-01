import sys, numpy as np
from pathlib import Path
sys.path.insert(0,'scripts')
from eval_own_vio import _reference
from phone2vio.evaluate import umeyama
run=Path(sys.argv[1]); tr,pr=_reference(run); a0,a1=float(sys.argv[3]),float(sys.argv[4])
for f in sys.argv[2].split(','):
    d=np.loadtxt(f,ndmin=2); t=d[:,0]*1e-9; p=d[:,1:4]; t0=t[0]
    m=(t>=tr[0])&(t<=tr[-1]); t=t[m]; p=p[m]
    q=np.stack([np.interp(t,tr,pr[:,k]) for k in range(3)],axis=1)
    k=(t-t0>=a0)&(t-t0<a1)
    s,R,tt=umeyama(p[k],q[k],False); e=p@(s*R).T+tt-q
    print(f.split('/')[-2],'aligned on %.0f-%.0f s; error vector per 2 s [cm]:'%(a0,a1))
    print('  '+' '.join('%.0f:(%.0f,%.0f,%.0f)'%(a,*(100*e[np.searchsorted(t-t0,a)])) for a in np.arange(0,t[-1]-t0,2)))
