# lead_time.py <final_check log with trace=1> ...: how early a low count of points fitting the position
# precedes a map loss, per threshold; how often the count crosses the threshold with no loss within 1.5 s;
# the share of located time spent under it. Used for "Across a loss" in docs/OWN_VIO.md (1 Dec 2026).
import re
import statistics as st
import sys

for th in (20, 30, 40, 60):
    leads, false, total, under = [], 0, 0.0, 0.0
    for log in sys.argv[1:]:
        txt = open(log).read()
        fr = [(float(m[1]), int(m[2])) for m in re.finditer(r"trace \d+ ([\d.]+) s: .*?fitting (\d+)", txt)]
        loss = [float(m[1]) for m in re.finditer(r"frame \d+ \(([\d.]+) s\): map lost", txt)]
        t = [f[0] for f in fr]
        fit = [f[1] for f in fr]
        total += t[-1] - t[0]
        for tl in loss:
            idx = [i for i, x in enumerate(t) if x < tl]
            if not idx:
                continue
            i = j = idx[-1]
            while j >= 0 and fit[j] < th and tl - t[j] < 5:
                j -= 1
            leads.append(tl - t[j + 1] if j < i else 0.0)
        for i in range(1, len(fit)):
            if fit[i] < th <= fit[i - 1] and not any(0 <= tl - t[i] <= 1.5 for tl in loss):
                false += 1
        under += sum(t[i] - t[i - 1] for i in range(1, len(t)) if fit[i] < th)
    print(f"fitting < {th}: lead before the loss median {st.median(leads):.2f} s, under 0.1 s in "
          f"{100 * sum(x < 0.1 for x in leads) / len(leads):.0f} % of {len(leads)} losses; crossings with no loss "
          f"within 1.5 s: {false}; located time under it {100 * under / total:.0f} %")
