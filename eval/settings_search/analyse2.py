import subprocess, re, sys, os, glob, json
S=os.path.dirname(os.path.abspath(__file__))
D=sys.argv[1]
recs={'76f5cdbb01':'stray-se','1b44435d50':'stray-nolidar','9559250e9a':'stray-nolidar','c4f26ee668':'phone-2026-11-30','5027634d8d':'phone-2026-11-30','74f9907916':'phone-2026-11-30','77140aa721':'phone-2026-11-30'}
settings=[l.strip() for l in open(S+'/settings2.txt')]
res={}  # rec -> setting idx -> seed -> (rmse cm, covered, scale, scaled, score, secs)
for r,g in recs.items():
    files=sorted(glob.glob(f'{S}/out2/{r}/s*_?.txt'))
    out=subprocess.run([S+'/../reference_check',f'{D}/{g}/{r}']+files+(['x'] if len(files)==1 else []),capture_output=True,text=True).stdout
    for line in out.splitlines():
        m=re.match(r'.*/s(\d+)_(\d)\.txt: (\d+) pairs, covers (\d+) %, ([\d.]+) cm, size x ([\d.]+), then ([\d.]+) cm, score ([\d.]+)',line)
        if m:
            i,seed=int(m[1]),int(m[2])
            try: secs=float(re.search(r'real\s+([\d.]+)',open(f'{S}/out2/{r}/s{i}_{seed}.txt.time').read())[1])
            except Exception: secs=float('nan')
            res.setdefault(r,{}).setdefault(i,{})[seed]=(float(m[5]),int(m[4]),float(m[6]),float(m[7]),float(m[8]),secs)
        else:
            m=re.match(r'.*/s(\d+)_(\d)\.txt: not comparable',line)
            if m: res.setdefault(r,{}).setdefault(int(m[1]),{})[int(m[2])]=(float('nan'),0,float('nan'),float('nan'),9.99,float('nan'))
json.dump({'settings':settings,'res':res},open(S+'/res2.json','w'))
