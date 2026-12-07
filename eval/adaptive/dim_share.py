# dim_share.py <data/raw>: per recording, the share of frames whose mean brightness (luma at 240 rows,
# as the pass measures it) is under 30, and under 12 (the pass's darkShare), from rgb.mp4.
import sys, cv2, numpy as np
RAW = sys.argv[1]
recs = {'74f9907916': 'phone-2026-11-30', '5027634d8d': 'phone-2026-11-30', '77140aa721': 'phone-2026-11-30',
        'c4f26ee668': 'phone-2026-11-30', '9559250e9a': 'stray-nolidar', '1b44435d50': 'stray-nolidar', '76f5cdbb01': 'stray-se'}
for r, g in recs.items():
    cap = cv2.VideoCapture(f'{RAW}/{g}/{r}/rgb.mp4')
    m, i = [], 0
    while True:
        ok, fr = cap.read()
        if not ok: break
        if i % 2 == 0:
            y = cv2.cvtColor(fr, cv2.COLOR_BGR2YUV)[:, :, 0]
            h = y.shape[0]
            m.append(cv2.resize(y, (y.shape[1] * 240 // h, 240), interpolation=cv2.INTER_AREA).mean())
        i += 1
    m = np.array(m)
    print(f'{r}: {len(m)} frames read, brightness median {np.median(m):.0f}; under 30: {100*np.mean(m<30):.1f} %, under 12: {100*np.mean(m<12):.1f} %')
