# detector.py <recording folder> ...: how well a still detector on the IMU finds the moments
# in which ARKit says the phone stood still. Still by ARKit: speed under 3 cm/s over 0.4 s.
# Detector: over a window of 0.4 s the largest turn rate under G rad/s and the spread of the
# accelerometer under A g (imu.csv is in g). Prints, per setting, the share of frames called still, and of
# those how many ARKit calls still (precision), and how many of ARKit's still frames are found.
import sys
import numpy as np

for folder in sys.argv[1:]:
    imu = np.genfromtxt(folder + "/imu.csv", delimiter=",", skip_header=1)
    od = np.genfromtxt(folder + "/odometry.csv", delimiter=",", names=True)
    ti, acc, gyr = imu[:, 0], imu[:, 1:4], imu[:, 4:7]
    ta = od["timestamp"]
    pa = np.stack([od["x"], od["y"], od["z"]], 1)
    w = 0.4
    tk = ta[::2]
    j0 = np.searchsorted(ta, tk - w / 2)
    j1 = np.clip(np.searchsorted(ta, tk + w / 2), 0, len(ta) - 1)
    speed = np.linalg.norm(pa[j1] - pa[j0], axis=1) / np.maximum(ta[j1] - ta[j0], 1e-3)
    truth = speed < 0.03
    i0 = np.searchsorted(ti, tk - w / 2)
    i1 = np.searchsorted(ti, tk + w / 2)
    gmax = np.array([np.linalg.norm(gyr[a:b], axis=1).max() if b > a else np.inf for a, b in zip(i0, i1)])
    aspr = np.array([np.sqrt(((acc[a:b] - acc[a:b].mean(0)) ** 2).sum(1).mean()) if b > a + 2 else np.inf for a, b in zip(i0, i1)])
    print(f"{folder.split('/')[-1]}: still by ARKit {100 * truth.mean():.1f} % of frames; units: accel |a| median {np.median(np.linalg.norm(acc, axis=1)):.2f}")
    for G in (0.1, 0.15):
        for A in (0.003, 0.006, 0.012):
            det = (gmax < G) & (aspr < A)
            if det.sum() == 0:
                print(f"  G {G} A {A}: none"); continue
            print(f"  G {G:.2f} A {A:.2f}: called still {100 * det.mean():5.1f} %, precision {100 * truth[det].mean():5.1f} %, "
                  f"found {100 * det[truth].mean() if truth.any() else float('nan'):5.1f} %, median ARKit speed when called still {100 * np.median(speed[det]):.1f} cm/s")
