"""Camera delay (gyro vs image rotation) per stretch of constant exposure, one recording."""
import sys, csv
import numpy as np
from pathlib import Path
from phonevio.importers import load_recording as load
from phonevio.calib import default_calibration
from phonevio.video import probe
from phonevio.selfcalib.gyro_visual import calibrate, extract_visual_motion

root = Path(sys.argv[1])
rec = load(root)
info = probe(rec.video)
cam = default_calibration(rec, info).camera
rows = list(csv.reader(open(root / "camera.csv")))[1:]
ct = np.array([float(r[0]) for r in rows]); ex = np.array([round(float(r[4]) * 1e3, 1) for r in rows])
t0 = rec.frame_t_ns[0] * 1e-9
rel = ct - t0
# stretches of constant exposure (camera.csv has one row per second)
cuts = [0] + [i for i in range(1, len(ex)) if ex[i] != ex[i - 1]] + [len(ex)]
dur = (rec.frame_t_ns[-1] - rec.frame_t_ns[0]) * 1e-9
for a, b in zip(cuts, cuts[1:]):
    start = max(0.0, rel[a] if a > 0 else 0.0)
    end = rel[b] if b < len(ex) else dur
    if end - start < 5:
        print(f"  {ex[a]:5.1f} ms  {start:6.1f}-{end:6.1f} s: too short"); continue
    vm = extract_visual_motion(rec, cam, max_seconds=end - start, skip_seconds=start)
    try:
        r = calibrate(rec, vm, search_s=0.1, estimate_readout=False)
        print(f"  {ex[a]:5.1f} ms  {start:6.1f}-{end:6.1f} s: delay {r.td_s*1e3:+7.2f} +- {r.td_std_s*1e3:.2f} ms"
              f" (halves {r.td_halves_s[0]*1e3:+.1f} / {r.td_halves_s[1]*1e3:+.1f}), correlation {r.correlation:.2f}, {len(vm.t_a)} pairs")
    except ValueError as e:
        print(f"  {ex[a]:5.1f} ms  {start:6.1f}-{end:6.1f} s: {e}")
