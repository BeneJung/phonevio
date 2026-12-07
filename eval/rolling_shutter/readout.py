import sys
from pathlib import Path
from phonevio import cli, checks as chk
from phonevio.calib import default_calibration
from phonevio.selfcalib.gyro_visual import calibrate, extract_visual_motion
for s in sys.argv[1:]:
    rec = cli._load(Path(s)); _, info = chk.run_checks(rec, decode=False)
    calib = default_calibration(rec, info)
    vm = extract_visual_motion(rec, calib.camera, max_seconds=120, use_rotation_model=True)
    res = calibrate(rec, vm, search_s=0.5)
    print('%s: readout %s ms, axis %s, cost gain %s, observable %s, pairs %d' % (s[-10:], None if res.readout_s is None else round(1000*res.readout_s,1), res.readout_axis, None if res.readout_cost_gain is None else round(res.readout_cost_gain,4), res.readout_observable, len(vm.obs_pair)))
