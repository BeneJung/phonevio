import json,math,itertools,statistics as st
d=json.load(open('res.json')); S=d['settings']; R=d['res']
recs=[r for r in ['76f5cdbb01','1b44435d50','9559250e9a','c4f26ee668','5027634d8d','74f9907916','77140aa721'] if r in R]
seeds=['0','1','2']
ok=[i for i in range(1,len(S)+1) if all(len(R[r].get(str(i),{}))==3 for r in recs)]
def run(r,i,s): x=R[r][str(i)][s]; return (x[4],x[3])   # score, cm after size correction
def picked(r,P):
    # expected delivered error when each member is run once (all seed combinations), the run with the best score kept
    tot=[]
    for combo in itertools.product(seeds,repeat=len(P)):
        tot.append(min(run(r,i,s) for i,s in zip(P,combo))[1])
    return st.mean(tot)
base1={r:st.mean(run(r,1,s)[1] for s in seeds) for r in recs}
def value(P,rs): return math.exp(st.mean(math.log(max(picked(r,P),0.3)/max(base1[r],0.3)) for r in rs))
def seeds3(r): return min(run(r,1,s) for s in seeds)[1]
print('single run of the default, cm after size correction:',{r[:6]:round(base1[r],1) for r in recs})
print('three draws of the default (the switch today):',{r[:6]:round(seeds3(r),1) for r in recs},'ratio %.2f'%math.exp(st.mean(math.log(max(seeds3(r),0.3)/max(base1[r],0.3)) for r in recs)))
def greedy(rs,k,start=()):
    P=list(start)
    while len(P)<k:
        P.append(min((i for i in ok if i not in P),key=lambda i:value(P+[i],rs)))
    return P
for k in (1,2,3,4):
    P=greedy(recs,k)
    print(k,'chosen on all:',[S[i-1] for i in P],'ratio %.2f'%value(P,recs),{r[:6]:round(picked(r,P),1) for r in recs})
for k in (2,3):
    P=greedy(recs,k,start=(1,))
    print(k,'with the default kept:',[S[i-1] for i in P],'ratio %.2f'%value(P,recs),{r[:6]:round(picked(r,P),1) for r in recs})
print('leave one recording out (3 settings chosen on the other six, judged on the one left out):')
lo=[]
for r in recs:
    P=greedy([x for x in recs if x!=r],3)
    v=picked(r,P); lo.append(math.log(max(v,0.3)/max(base1[r],0.3)))
    print('  ',r[:6],[S[i-1] for i in P],'%.1f cm against %.1f single, %.1f three draws'%(v,base1[r],seeds3(r)))
print('  ratio %.2f'%math.exp(st.mean(lo)))
