import sys, numpy as np
from pathlib import Path
sys.path.insert(0,'scripts')
from eval_own_vio import _reference
from phone2vio.evaluate import umeyama
run=Path(sys.argv[1]); tr,pr=_reference(run); w=float(sys.argv[3])
def ang(R): return np.degrees(np.arccos(np.clip((np.trace(R)-1)/2,-1,1)))
for f in sys.argv[2].split(','):
    d=np.loadtxt(f,ndmin=2); t=d[:,0]*1e-9; p=d[:,1:4]
    m=(t>=tr[0])&(t<=tr[-1]); t=t[m]; p=p[m]; t0=t[0]
    q=np.stack([np.interp(t,tr,pr[:,k]) for k in range(3)],axis=1)
    s,R,tt=umeyama(p,q,False)
    out=[]
    for a in np.arange(0,t[-1]-t0-w/2,w/2):
        k=(t-t0>=a)&(t-t0<a+w)
        s1,R1,t1=umeyama(p[k],q[k],True)
        e=np.linalg.norm(p[k]@(s1*R1).T+t1-q[k],axis=1)
        out.append('%.0fs: %.0fdeg x%.2f %.0fcm'%(a,ang(R1@R.T),s1,100*np.sqrt((e**2).mean())))
    print(f.split('/')[-2]); print('   '+' | '.join(out))
