import sys,numpy as np
# distance between first and last position: ours and ARKit's
rec=sys.argv[1]; o=np.genfromtxt(rec+'/odometry.csv',delimiter=',',skip_header=1)
print('ARKit start-end %.3f m'%np.linalg.norm(o[-1,2:5]-o[0,2:5]))
for f in sys.argv[2:]:
    d=np.loadtxt(f,ndmin=2); print(f.split('/')[-2],f.split('/')[-1],'start-end %.3f m'%np.linalg.norm(d[-1,1:4]-d[0,1:4]))
