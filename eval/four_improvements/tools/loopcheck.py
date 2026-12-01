import sys,re,numpy as np
rec,traj=sys.argv[1],sys.argv[2]
o=np.genfromtxt(rec+'/odometry.csv',delimiter=',',skip_header=1); tr=o[:,0]; pr=o[:,2:5]
d=np.loadtxt(traj,ndmin=2); t0=d[0,0]*1e-9
# The log's times count from the first frame used; without frames from before the recording that is the trajectory's first time.
for l in open(traj+'.log'):
    m=re.match(r'loop ([\d.]+) s -> ([\d.]+) s: (\d+) of (\d+) matches fit; B from A by the odometry ([\d.]+) m, by the points ([\d.]+) m; drift ([\d.]+)',l)
    if m:
        ta,tb=float(m[1])+t0,float(m[2])+t0
        a=np.array([np.interp(ta,tr,pr[:,k]) for k in range(3)]); b=np.array([np.interp(tb,tr,pr[:,k]) for k in range(3)])
        print('  %s -> %s s, %s fit: B from A: odometry %s m, loop %s m, ARKit %.3f m'%(m[1],m[2],m[3],m[5],m[6],np.linalg.norm(b-a)))
