import sys, numpy as np
rec=sys.argv[1]; w=float(sys.argv[3]) if len(sys.argv)>3 else 4.0
o=np.genfromtxt(rec+'/odometry.csv',delimiter=',',skip_header=1)
tr=o[:,0]; pr=o[:,2:5]
for f in sys.argv[2].split(','):
    d=np.loadtxt(f,ndmin=2); t=d[:,0]*1e-9; p=d[:,1:4]
    q=np.stack([np.interp(t,tr,pr[:,k]) for k in range(3)],axis=1)
    t0=tr[0]; out=[]
    for a in np.arange(t[0]-t0,t[-1]-t0-w/2,w):
        k=np.where((t-t0>=a)&(t-t0<a+w))[0]
        if len(k)<8: continue
        lo=np.linalg.norm(np.diff(p[k][::5],axis=0),axis=1).sum(); lr=np.linalg.norm(np.diff(q[k][::5],axis=0),axis=1).sum()
        out.append('%.0f:%.2f(%.1fm)'%(a,lo/max(lr,1e-6),lr))
    print(f.split('/')[-1],'path length ours/ARKit per %.0f s (ARKit metres):\n  '%w,' '.join(out))
    lg=[l for l in open(f+'.log') if 'lost' in l or 'started' in l]
    print('  maps:',' | '.join(l.split(':')[0].replace('frame ','')+(' lost' if 'lost' in l else ' start') for l in lg))
