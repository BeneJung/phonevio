import sys, numpy as np
from scipy.spatial.transform import Rotation
np.set_printoptions(precision=2,suppress=True)
w=np.load(sys.argv[1]); fr,ark=w['frames'],w['arkit']
for key in ['rel_0.1','rel_0.5']:
    rel=w[key]; i=rel[:,0].astype(int); j=rel[:,1].astype(int)
    R=Rotation.from_rotvec(rel[:,2:5]); cl=-R.inv().apply(rel[:,5:8])
    ca=Rotation.from_quat(ark[i,5:9]).inv().apply(ark[j,2:5]-ark[i,2:5])
    print(key,'corr\n',np.corrcoef(cl.T,ca.T)[:3,3:])
    d=np.linalg.norm(cl-ca,axis=1); print(' |c_l - c_a| med %.2f cm p90 %.2f ; per axis med abs'%(100*np.median(d),100*np.percentile(d,90)),100*np.median(abs(cl-ca),axis=0),'step med',100*np.median(np.linalg.norm(ca,axis=1)))
for key in ['rel_0.1','rel_0.5']:
    rel=w[key]; i=rel[:,0].astype(int); j=rel[:,1].astype(int)
    R=Rotation.from_rotvec(rel[:,2:5]); cl=-R.inv().apply(rel[:,5:8])
    ca=Rotation.from_quat(ark[i,5:9]).inv().apply(ark[j,2:5]-ark[i,2:5])
    M=np.linalg.lstsq(cl,ca,rcond=None)[0].T; print(key,'M (ca = M cl)\n',M)
    # robust: iterate
    for _ in range(5):
        r=np.linalg.norm(ca-cl@M.T,axis=1); k=r<np.percentile(r,70); M=np.linalg.lstsq(cl[k],ca[k],rcond=None)[0].T
    print(' robust M\n',M,' residual med %.2f cm'%(100*np.median(np.linalg.norm(ca-cl@M.T,axis=1))))
