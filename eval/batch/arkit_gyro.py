# arkit_gyro.py: the clock offset between ARKit's poses (odometry.csv) and the gyroscope (imu.csv), from the
# files alone: the turn between consecutive poses against the gyro's turn over the same interval, shifted.
import numpy as np, csv
R = "/tmp/vio_p/data/raw/"
recs = {"77140aa721": "phone-2026-11-30", "9559250e9a": "stray-nolidar", "76f5cdbb01": "stray-se", "ae44866562": "phone-2026-12-01", "74f9907916": "phone-2026-11-30", "5027634d8d": "phone-2026-11-30"}
def table(p):
    rows = list(csv.reader(open(p))); h = [x.strip() for x in rows[0]]
    a = np.array([[float(v) if v.strip() else np.nan for v in r[:len(h)]] for r in rows[1:] if len(r) >= len(h)])
    return {k: a[:, i] for i, k in enumerate(h)}
for n, f in recs.items():
    od, im = table(R + f + "/" + n + "/odometry.csv"), table(R + f + "/" + n + "/imu.csv")
    t = od["timestamp"]; q = np.stack([od[k] for k in ("qx", "qy", "qz", "qw")], 1)
    dot = np.abs((q[1:] * q[:-1]).sum(1)).clip(0, 1); ang = 2 * np.arccos(dot)
    ti = im["timestamp"]; w = np.sqrt(im["alpha_x"] ** 2 + im["alpha_y"] ** 2 + im["alpha_z"] ** 2)
    cum = np.r_[0, np.cumsum(0.5 * (w[1:] + w[:-1]) * np.diff(ti))]
    ok = (t[:-1] > ti[0] + 0.1) & (t[1:] < ti[-1] - 0.1) & (np.diff(t) < 0.03)
    sh = np.arange(-40, 40.01, 0.25) / 1000
    e = np.array([np.mean((np.interp(t[1:][ok] + s, ti, cum) - np.interp(t[:-1][ok] + s, ti, cum) - ang[ok]) ** 2) for s in sh])
    k = e.argmin()
    print(f"{n}: ARKit's poses fit the gyro best at t_imu = t_pose {1000*sh[k]:+.2f} ms (misfit {1e3*np.sqrt(e[k]):.3f} mrad per step; at +16.7 ms {1e3*np.sqrt(e[np.abs(sh-0.01675).argmin()]):.3f}, at 0 {1e3*np.sqrt(e[np.abs(sh).argmin()]):.3f})")
