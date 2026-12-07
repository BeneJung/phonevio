import sys,subprocess,re,os
S,RAW=sys.argv[1],sys.argv[2]; variants=sys.argv[3].split(',')
recs={'77140aa721':'phone-2026-11-30','74f9907916':'phone-2026-11-30','5027634d8d':'phone-2026-11-30','9559250e9a':'stray-nolidar','76f5cdbb01':'stray-se'}
def ate(traj,odo,d):
    o=subprocess.run(['python3',S+'/ate.py',traj,odo,str(d)],capture_output=True,text=True).stdout
    m=re.search(r'ATE ([0-9.]+) cm',o); return float(m.group(1)) if m else None
print('%-11s'%'rec','  '.join('%-20s'%v for v in variants))
for r,g in recs.items():
    odo=f'{RAW}/{g}/{r}/odometry.csv'; row=[]
    for v in variants:
        vals=[]
        for s in range(3):
            o=f'{S}/fvl2/{r}_{v}_s{s}.out'; t=f'{S}/fvl2/{r}_{v}_s{s}.txt'
            if not os.path.exists(o): vals.append(None); continue
            out=open(o).read(); m=re.search(r'used ([0-9.]+) ms',out)
            d=float(m.group(1))/1000 if m else (0.0133 if g.startswith('phone') else 0.015)
            vals.append(ate(t,odo,d) if os.path.exists(t) and os.path.getsize(t)>0 else None)
        ok=[x for x in vals if x is not None]
        row.append((('%5.1f'%(sum(ok)/len(ok))) if ok else '  -  ')+' ('+'/'.join('%.0f'%x if x is not None else '-' for x in vals)+')')
    print('%-11s'%r,'  '.join('%-20s'%x for x in row))
