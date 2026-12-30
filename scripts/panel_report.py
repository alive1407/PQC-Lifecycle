"""Reconcile test choices and raw operations. Report paired process statistics."""
import argparse,csv,hashlib,itertools,json,math,statistics as st
from pathlib import Path
from collections import defaultdict
from study import ROOT
from panel_study import sha
from analyze import interval
from pressure import aggregate
import numpy as np

BACK=['MANAGED','BYTES','HANDLE']
POL=BACK+['RULE','SLOPE','ADAPTIVE']
ALG=['KEM','SIGN']
GRID=list(itertools.product(ALG,[1,4],[2,8,32,64]))
def require(value,msg):
    if not value: raise ValueError(msg)
def read(p):
    with p.open() as stream: return list(csv.DictReader(stream))
def sealed(p):
    require(p.with_suffix('.sha256').read_text().strip()==sha(p),'Unsealed or changed '+p.name)
    return read(p)
def costs(rows):
    profiles=defaultdict(dict)
    for r in rows:
        k=r['algorithm'],int(r['workers']),r['backend']
        rep=int(r['rep'])
        times=int(r['one_ns']),int(r['many_ns'])
        require(min(times)>0 and rep not in profiles[k],'Calibration repetitions')
        profiles[k][rep]=times
    require(set(profiles)==set(itertools.product(ALG,[1,4],BACK)),'Incomplete calibration')
    out={}
    for key,pairs in profiles.items():
        require(set(pairs)==set(range(11)),'Calibration gap')
        one,many=map(st.median,zip(*pairs.values()))
        slope=max(1,(many-one)/23)
        out[key]=(max(0,one-slope),slope)
    return out
def choice(fit,alg,w,n,p,eligible=BACK):
    if p in BACK: return p
    if p=='RULE': return 'HANDLE' if alg=='KEM' else 'MANAGED'
    def score(b):
        fixed,per=fit[alg,w,b]
        return (fixed if p=='ADAPTIVE' else 0)+n*per
    return min(eligible,key=score)
def check_block(rows,id,fit):
    require(len(rows)==96,'Block length')
    found=set()
    for idx,r in enumerate(rows):
        a,w,n,p=r['algorithm'],int(r['workers']),int(r['calls']),r['policy']
        k=a,w,n,p
        require((a,w,n) in GRID and p in POL and k not in found,'Unknown or duplicate cell')
        require(int(r['block'])==id and int(r['order'])==idx,'Block index')
        require(r['backend']==choice(fit,a,w,n,p),'Wrong backend')
        tt=int(r['total_ns'])
        lat=list(map(int,r['latency_ns'].split()))
        require(len(lat)==n and 0<min(lat)<=max(lat)<=tt,'Latency integrity')
        found.add(k)
        if idx%6==0: first=(a,w,n)
        require(first==(a,w,n),'Unpaired scenario')
def rotations(rows,fit):
    require(len(rows)>0 and len(rows)%2==0,'Missing rotations')
    n=len(rows)//2
    for index,r in enumerate(rows):
        i=index%n+1
        a=['SIGN','KEM'][index//n]
        prev=1 if i==1 else int(rows[index-1]['remaining_slots'])
        eligible=['HANDLE'] if i%3==0 else ['MANAGED','HANDLE']
        b=choice(fit,a,4,[2,8,32,64][(i-1)%4],'ADAPTIVE',eligible)
        require((r['algorithm'],r['backend'],r['policy'])==(a,b,'NATIVE_ONLY' if i%3==0 else 'NO_BYTE_JNI'),'Rotation choice')
        for k,v in dict(round=i,version=i+1,planned=[2,8,32,64][(i-1)%4],overlap_slots=prev+int(b=='HANDLE'),
                        remaining_slots=int(b=='HANDLE'),old_checked=4,new_checked=1,stale_denied=1,
                        policy_denied=1,exception_released=1).items():require(int(r[k])==v,'Invalid '+k)
        require(0<=int(r['publication_us'])<=int(r['rotation_us']),'Clock ordering')
    return [{k:int(v) if v.isdigit() else v for k,v in r.items()} for r in rows]
def save(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
def evaluate(root,rotation,out):
    pressures=aggregate(read(rotation.with_name("capacity.csv")))
    meta=json.loads((root/'environment.json').read_text())
    n=meta['blocks']
    require(1<=n<=100 and meta['profile']=='session-v1','Bad count')
    files=list((ROOT/'src/main/java/lab/pqc').glob('*.java'))+list((ROOT/'native').glob('*.[ch]'))+[ROOT/'scripts/panel_study.py',ROOT/'dependencies.sha256']
    require({p.name:sha(p) for p in files}==meta['source_hashes'],'Source differs from measured build')
    fit=costs(sealed(root/'calibration.csv'))
    require(len(list(root.glob('block-*.csv')))==n,'Extra or missing blocks')
    data=[]; sums=defaultdict(list); tails=defaultdict(list); cells=defaultdict(list)
    for i in range(1,n+1):
        rows=sealed(root/f'block-{i:02d}.csv')
        check_block(rows,i,fit)
        for p in POL:
            group=[r for r in rows if r['policy']==p]
            lat=[int(v)/1e6 for r in group for v in r['latency_ns'].split()]
            ms=sum(int(r['total_ns']) for r in group)/1e6
            p99=float(np.quantile(lat,.99))
            sums[p].append(ms);tails[p].append(p99)
            data.append(dict(block=i,policy=p,total_ms=ms,p99_ms=p99,calls=len(lat)))
            for r in group:
                cells[r['algorithm'],int(r['workers']),int(r['calls']),p].append(int(r['total_ns'])/1e6)
    summary=[]
    for p in POL:
        ratios=np.array(sums[p])/np.array(sums['RULE'])
        lo,hi=interval(ratios)
        summary.append(dict(policy=p,median_ms=st.median(sums[p]),median_p99_ms=st.median(tails[p]),
                            ratio_to_rule=float(np.median(ratios)),lower=lo,upper=hi))
    points=[dict(algorithm=a,workers=w,calls=k,policy=p,selected=choice(fit,a,w,k,p),
                 median_ms=st.median(cells[a,w,k,p])) for a,w,k in GRID for p in POL]
    events=rotations(read(rotation),fit)
    audit=dict(blocks=n,sessions=n*96,checked_calls=sum(d['calls'] for d in data),
               rotations=len(events),rotation_calls=len(events)*5,peak_slots=max(r['overlap_slots'] for r in events),
               stale_denied=len(events),policy_denied=len(events),cpu=meta['cpu'],platform=meta['platform'])
    out.mkdir(exist_ok=True,parents=True)
    save(out/'pressure.csv',pressures)
    save(out/'blocks.csv',data); save(out/'summary.csv',summary); save(out/'cells.csv',points)
    save(out/'model.csv',[dict(algorithm=a,workers=w,backend=b,fixed_ns=f,per_call_ns=s) for (a,w,b),(f,s) in sorted(fit.items())])
    (out/'audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    payload=json.dumps(dict(audit=audit,summary=summary,cells=points,events=events,pressure=pressures),allow_nan=False,separators=(',',':')).replace('<','\\u003c')
    page=(ROOT/'scripts/panel.html').read_text().replace('/*PAYLOAD*/null',payload)
    (out/'Panel.html').write_text(page)
    print(json.dumps(audit))
    return audit
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('root',type=Path);ap.add_argument('rotation',type=Path);ap.add_argument('out',type=Path)
    args=ap.parse_args()
    evaluate(args.root,args.rotation,args.out)
