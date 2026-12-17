import sys, numpy as np
from scipy.spatial.transform import Rotation
w=np.load(sys.argv[1]); imu=np.loadtxt(sys.argv[2]); delay=float(sys.argv[3])
fr,ark=w['frames'],w['arkit']
ti=imu[:,0]; 
def gyro_rot(a,b,bias=np.zeros(3)):
    m=(ti>=a)&(ti<b); idx=np.flatnonzero(m)
    R=Rotation.identity()
    tt=a
    for k in idx:
        dt=ti[k]-tt; g=imu[max(k-1,0),1:4]-bias; R=R*Rotation.from_rotvec(g*dt); tt=ti[k]
    R=R*Rotation.from_rotvec((imu[idx[-1] if len(idx) else 0,1:4]-bias)*(b-tt)) if len(idx) else Rotation.from_rotvec((imu[np.searchsorted(ti,a)-1,1:4]-bias)*(b-a))
    return R
for key in ['rel_0.1','rel_0.5','rel_1']:
    rel=w[key]; i=rel[:,0].astype(int); j=rel[:,1].astype(int)
    Rg=[gyro_rot(fr[a,1]+delay,fr[b,1]+delay) for a,b in zip(i,j)]
    # LiDAR: X_j = R X_i ; camera rotation i->j in camera axes: R_ci_cj = R^T
    Rl=Rotation.from_rotvec(rel[:,2:5]).inv()
    # ARKit camera axes: x right,y up,z back -> ours x right,y down,z fwd: diag(1,-1,-1)
    F=Rotation.from_matrix(np.diag([1.,-1,-1]))
    Ra=(Rotation.from_quat(ark[i,5:9]).inv()*Rotation.from_quat(ark[j,5:9])); Ra=F*Ra*F
    eg_l=np.degrees(np.array([(g.inv()*l).magnitude() for g,l in zip(Rg,Rl)]))
    eg_a=np.degrees(np.array([(g.inv()*a).magnitude() for g,a in zip(Rg,Ra)]))
    el_a=np.degrees((Rl.inv()*Ra).magnitude())
    print(key,len(rel),'gyro-LiDAR med %.3f p90 %.3f | gyro-ARKit med %.3f p90 %.3f | LiDAR-ARKit med %.3f p90 %.3f'%(np.median(eg_l),np.percentile(eg_l,90),np.median(eg_a),np.percentile(eg_a,90),np.median(el_a),np.percentile(el_a,90)))
    b=fr[i,0]; 
print('magnitudes only')
for key in ['rel_0.1','rel_0.5']:
    rel=w[key]; i=rel[:,0].astype(int); j=rel[:,1].astype(int)
    for d in [0.0,0.015,0.039]:
        ag=np.degrees(np.array([gyro_rot(fr[a,1]+d,fr[b,1]+d).magnitude() for a,b in zip(i,j)]))
        al=np.degrees(np.linalg.norm(rel[:,2:5],axis=1))
        aa=np.degrees((Rotation.from_quat(ark[i,5:9]).inv()*Rotation.from_quat(ark[j,5:9])).magnitude())
        print(key,'delay',d,'|gyro-LiDAR| med %.3f p90 %.3f  |gyro-ARKit| med %.3f p90 %.3f  |LiDAR-ARKit| med %.3f'%(np.median(abs(ag-al)),np.percentile(abs(ag-al),90),np.median(abs(ag-aa)),np.percentile(abs(ag-aa),90),np.median(abs(al-aa))))
# axis check: mean rotvec correlation
rel=w['rel_0.1']; i=rel[:,0].astype(int); j=rel[:,1].astype(int)
G=np.array([gyro_rot(fr[a,1]+0.015,fr[b,1]+0.015).as_rotvec() for a,b in zip(i,j)])
L=Rotation.from_rotvec(rel[:,2:5]).inv().as_rotvec()
A=(Rotation.from_quat(ark[i,5:9]).inv()*Rotation.from_quat(ark[j,5:9])).as_rotvec()
np.set_printoptions(precision=2,suppress=True)
print('corr gyro vs lidar\n',np.corrcoef(G.T,L.T)[:3,3:]); print('corr gyro vs arkit\n',np.corrcoef(G.T,A.T)[:3,3:])
