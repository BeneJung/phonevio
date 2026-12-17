import sys, numpy as np
from scipy.spatial.transform import Rotation
w=np.load(sys.argv[1]); fr,ark=w['frames'],w['arkit']
g=np.genfromtxt(sys.argv[2],delimiter=',',skip_header=1,usecols=(0,8))
for key in ['rel_0.1','rel_0.5']:
    rel=w[key]; i=rel[:,0].astype(int); j=rel[:,1].astype(int)
    R=Rotation.from_rotvec(rel[:,2:5]); cl=-R.inv().apply(rel[:,5:8])
    ca=Rotation.from_quat(ark[i,5:9]).inv().apply(ark[j,2:5]-ark[i,2:5])
    b=np.interp(fr[i,1],g[:,0],g[:,1]); d=100*np.linalg.norm(cl-ca,axis=1); st=100*np.linalg.norm(ca,axis=1)
    for lo,hi in [(0,12),(12,30),(30,60),(60,255)]:
        m=(b>=lo)&(b<hi)
        if m.sum()>5: print(key,'brightness %3d-%3d: %4d pairs, |LiDAR-ARKit| med %.2f cm p90 %.2f, ARKit step med %.1f cm, points %.0f, x-slope %.2f'%(lo,hi,m.sum(),np.median(d[m]),np.percentile(d[m],90),np.median(st[m]),np.median(rel[m,8]),np.polyfit(cl[m,0],ca[m,0],1)[0]))
