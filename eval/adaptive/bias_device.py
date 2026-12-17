# bias_device.py <gate dir>: is the gyro bias a property of the phone? The oracle vectors (bias_gate.py) side by
# side per phone, and route (d): the bias carried over from the same phone's other recordings, leave-one-out,
# (d1) their oracle biases (ARKit once per phone, as a calibration) and (d2) their first-pass fits (no ARKit).
import sys, json, glob, os
import numpy as np
D = np.degrees(1) * 3600
PHONE = {'74f9907916': 'A', '5027634d8d': 'A', '77140aa721': 'A', 'c4f26ee668': 'A', 'ae44866562': 'A',
         '9559250e9a': 'B', '1b44435d50': 'B', '76f5cdbb01': 'C'}
o = {os.path.basename(f)[:-5]: json.load(open(f)) for f in glob.glob(sys.argv[1] + '/*.json')}
print('phone A: the phone-2026-* recordings (our app); B: stray-nolidar; C: stray-se. deg/h, camera axes')
for r in sorted(o, key=lambda r: (PHONE[r], r)):
    x = o[r]; orc = np.array(x['oracle'])
    oth = [q for q in o if PHONE[q] == PHONE[r] and q != r]
    line = f'{PHONE[r]} {r} {x["seconds"]:6.1f} s  oracle {np.round(orc * D).astype(int)}  halves differ {np.linalg.norm(np.subtract(x["half1"], x["half2"])) * D:5.0f}'
    if oth:
        d1 = np.mean([o[q]['oracle'] for q in oth], 0); d2 = np.mean([o[q]['firstpass'] for q in oth], 0)
        line += f'   (d1) off {np.linalg.norm(d1 - orc) * D:5.0f}  (d2) off {np.linalg.norm(d2 - orc) * D:5.0f}'
    print(line)
