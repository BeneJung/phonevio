import sys,subprocess,re,glob,os,statistics as st
S=os.path.dirname(os.path.abspath(__file__)); D=sys.argv[1]
recs={'74f9907916':'phone-2026-11-30','5027634d8d':'phone-2026-11-30','77140aa721':'phone-2026-11-30','9559250e9a':'stray-nolidar','76f5cdbb01':'stray-se'}
print('%-14s'%''+''.join('%22s'%r[:6] for r in recs))
for l in sys.argv[2:]:
    row='%-14s'%l
    for r,g in recs.items():
        fs=sorted(glob.glob(f'{S}/rs/{l}/{r}_[0-9].txt'))
        out=subprocess.run([S+'/reference_check',f'{D}/{g}/{r}']+fs+fs[:1],capture_output=True,text=True).stdout
        v=[(float(m[1]),float(m[2]),float(m[3])) for m in re.finditer(r'%, ([\d.]+) cm, size x ([\d.]+), then ([\d.]+) cm',out)][:len(fs)]
        row+='%22s'%('%.1f x%.2f (%.1f)'%tuple(st.mean(c) for c in zip(*v))) if v else '%22s'%'-'
    print(row)
