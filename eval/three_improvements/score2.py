# score2.py <data/raw> <label> ...: per recording the mean distance from ARKit over the seeds and its range (lowest-highest)
import sys,subprocess,re,glob,os,statistics as st
S=os.path.dirname(os.path.abspath(__file__)); D=sys.argv[1]
recs={'74f9907916':'phone-2026-11-30','5027634d8d':'phone-2026-11-30','77140aa721':'phone-2026-11-30','9559250e9a':'stray-nolidar','76f5cdbb01':'stray-se'}
print('%-10s'%''+''.join('%20s'%r[:6] for r in recs))
for l in sys.argv[2:]:
    row='%-10s'%l
    for r,g in recs.items():
        fs=sorted(glob.glob(f'{S}/rs/{l}/{r}_[0-9].txt'))
        out=subprocess.run([S+'/reference_check',f'{D}/{g}/{r}']+fs,capture_output=True,text=True).stdout
        v=[float(m[1]) for m in re.finditer(r'%, ([\d.]+) cm, size x',out)][:len(fs)]
        row+='%20s'%('%.1f (%.1f-%.1f)'%(st.mean(v),min(v),max(v)) if v else '-')
    print(row)
