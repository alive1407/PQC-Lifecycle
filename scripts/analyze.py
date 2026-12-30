"""Validate complete blocks, summarize process-level outcomes and produce an offline dashboard."""
from pathlib import Path
import argparse
import itertools
import json

from audit import design, verify_stages, verify_forks
import numpy as np
import pandas as pd
from study import conditions,validate,THREADS,MODES,ALG,BACK,ROOT

CELL=['algorithm','backend','origin','operations','collector','path']
METRICS=['open','slots','submissions','submitted_bytes','heap_bytes','rss_kib','gc','glibc_bytes']
PERF=['threads','mode','algorithm','backend']

def check(flag,detail):
    if not flag: raise ValueError(detail)

def load(root,primary=False):
    facts=json.loads((root/'manifest.json').read_text())
    dirs=sorted(root.glob('block-*'),key=lambda p:int(p.name.split('-')[1]))
    check(len(dirs)==(30 if primary else facts.get('expected_blocks',1)),'Missing blocks')
    cells={c for c in conditions() if not primary or c[2:]==('GENERATE',100,'G1','normal')}
    grid=design(root,facts,len(dirs),primary)
    frames=[]; times=[]
    for i,d in enumerate(dirs,1):
        check((d/'COMPLETE').exists() and d.name==f'block-{i:02d}',f'Incomplete block {d}')
        if 'build_sha256' in facts:
            check((d/'COMPLETE').read_text().startswith('{'),'Extended block requires an integrity marker')
        if not primary and (d/'COMPLETE').read_text().startswith('{'):
            from campaign import verified
            files=[d/'jmh.csv',d/'stages.csv']
            if (d/'jmh_details.json').exists():
                # Exported summaries include a separate checksum marker.
                files.append(d/'jmh_details.json')
            else:
                files.extend(d/f'{k}.json' for k in range(48))
            check(verified(d/'COMPLETE',files),'Bad block marker')
        df=pd.read_csv(d/'stages.csv')
        check(set(df.block)=={i} and set(df.order)==set(range(len(cells))),'Trial identifiers')
        check(not df.isna().any().any() and len(df)==7*len(cells),'Invalid stage count')
        check(set(df[CELL].itertuples(index=False,name=None))==cells,'Missing condition')
        for _,g in df.groupby('order'):
            check(len(g[CELL].drop_duplicates())==1,'Mixed trial')
            r=g.iloc[0]
            validate(g.to_dict('records'),r.backend,r.origin,r.operations,r.path)
            expected=['baseline','opened','before_call' if r.operations==1 else 'mid_batch','checked',
                      'retained' if r.path=='held' else 'closed','gc_requested','after_load']
            check(g.event.tolist()==expected,'Event labels')
        verify_stages(d,grid[i-1][1],df,CELL,facts)
        frames.append(df)
        if primary: continue
        j=pd.read_csv(d/'jmh.csv')
        target=set(itertools.product(THREADS,MODES,ALG,BACK))
        check(set(j[PERF].itertuples(index=False,name=None))==target and len(j)==len(target),'JMH grid')
        check(set(j.block)=={i} and set(j.order)==set(range(len(target))),'JMH identifiers')
        check(set(j.iterations)=={facts['measurements']},'Iteration mismatch')
        for mode,unit in [('sample','us/op'),('thrpt','ops/s')]:
            sub=j[j['mode']==mode]
            check(set(sub.unit)=={unit},'JMH units')
            values=sub[['score','p50_us','p95_us'] if mode=='sample' else ['score']]
            check(np.isfinite(values).all().all() and (values>0).all().all(),'Bad JMH metrics')
            if mode=='sample': check((sub.p95_us>=sub.p50_us).all(),'Reversed percentiles')
        verify_forks(d,i,grid[i-1][0],facts['profile']=='extended')
        times.append(j)
    return facts,pd.concat(frames,ignore_index=True),pd.concat(times,ignore_index=True) if times else None

def interval(x):
    # Equal-weight matched process blocks. Fixed seed permits exact replay.
    x=np.array(x,dtype=float)
    if len(x)<10: return [None,None]
    draws=np.random.default_rng(991).choice(x,(10000,len(x)),replace=True)
    return list(np.quantile(np.median(draws,axis=1),[.025,.975]))

def contrast(df,groups,value,ratio=False):
    rows=[]
    for key,part in df.groupby(groups):
        pivot=part.pivot(index='block',columns='backend',values=value)
        for ref in ['BYTES','MANAGED']:
            diff=pivot.HANDLE/pivot[ref] if ratio else pivot.HANDLE-pivot[ref]
            lo,hi=interval(diff)
            rows.append(dict(zip(groups,key if isinstance(key,tuple) else (key,)))|
                dict(metric=value,reference=ref,n=len(diff),estimate=diff.median(),low=lo,high=hi))
    return rows

def replication(root,out):
    facts,stages,_=load(root,True)
    final=stages[stages.stage=='T6'].copy()
    final['rss_mib']=final.rss_kib/1024
    final['heap_mib']=final.heap_bytes/2**20
    final['glibc_mib']=final.glibc_bytes/2**20
    cols=['submitted_bytes','rss_mib','heap_mib','glibc_mib']
    summary=final.groupby(['algorithm','backend'])[cols].median().reset_index()
    summary.to_csv(out/'repeat_medians.csv',index=False)
    effects=[]
    for c in cols: effects+=contrast(final,['algorithm'],c)
    pd.DataFrame(effects).to_csv(out/'paired_differences.csv',index=False)
    print('Validated 30 blocks x 6 lifecycle conditions on',facts['platform'])
    return summary.to_dict('records')

def campaign_summary(facts,df,j,out):
    """One count per cell and process block. Never count checkpoints as independent runs."""
    n=facts.get('expected_blocks',1)
    coverage=[]
    for phase,data,keys in [('timing',j,PERF),('lifecycle',df[df.stage=='T6'],CELL)]:
        for cell,group in data.groupby(keys):
            check(len(group)==n and set(group.block)==set(range(1,n+1)), 'Incomplete replication')
            coverage.append(dict(phase=phase,**dict(zip(keys,cell)),processes=len(group),expected=n))
    check(len(coverage)==96,'Unexpected campaign size')
    pd.DataFrame(coverage).to_csv(out/'coverage.csv',index=False)
    effects=[]
    groups=[k for k in CELL if k!='backend']
    final=df[df.stage=='T6'].copy()
    final['rss_mib']=final.rss_kib/1024
    final['heap_mib']=final.heap_bytes/2**20
    final['glibc_mib']=final.glibc_bytes/2**20
    for metric in ['rss_mib','heap_mib','glibc_mib','submitted_bytes','submissions','slots','open']:
        effects+=contrast(final,groups,metric)
    pd.DataFrame(effects).to_csv(out/'lifecycle_differences.csv',index=False)
    audit={'profile':facts['profile'],'conditions':96,'blocks':n,'jmh_forks':len(j),
           'lifecycle_jvms':len(final),'checkpoints':len(df),'checked_calls':int(final.calls.sum()),
           'full_30':facts.get('profile')=='extended' and n==30,
           'scope':'Lifecycle, JNI traffic, resource and timing measurements only.'}
    (out/'coverage.json').write_text(json.dumps(audit,indent=2)+'\n')

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('root',type=Path)
    ap.add_argument('--repeat',type=Path)
    ap.add_argument('--out',required=True,type=Path)
    ap.add_argument('--repeat-only',action='store_true')
    args=ap.parse_args()
    out=args.out
    out.mkdir(exist_ok=True,parents=True)
    reps=replication(args.repeat,out) if args.repeat else []
    if args.repeat_only:
        check(bool(reps),'Need --repeat')
        return
    facts,df,j=load(args.root)
    campaign_summary(facts,df,j,out)
    latency=j[j['mode']=='sample']
    rate=j[j['mode']=='thrpt'].copy()
    rate['ops_s']=rate.score
    groups=['algorithm','threads']
    effects=contrast(rate,groups,'ops_s',True)
    for col in ['p50_us','p95_us']: effects+=contrast(latency,groups,col,True)
    pd.DataFrame(effects).to_csv(out/'paired_ratios.csv',index=False)
    keys=['block','threads','algorithm','backend']
    table=latency[keys+['p50_us','p95_us']].merge(rate[keys+['ops_s']],on=keys,validate='one_to_one')
    table=table.groupby(keys[1:])[['p50_us','p95_us','ops_s']].median().reset_index()
    table.to_csv(out/'performance.csv',index=False)
    life=df.groupby(CELL+['stage'])[METRICS].median().reset_index()
    life.to_csv(out/'lifecycle.csv',index=False)
    data=dict(facts=facts,blocks=df.block.nunique(),life=life.to_dict('records'),
              perf=table.to_dict('records'),repeat=reps)
    page=(ROOT/'scripts/dashboard.html').read_text()
    payload=json.dumps(data,allow_nan=False,separators=(',',':')).replace('<','\\u003c')
    (out/'dashboard.html').write_text(page.replace('/*DATA*/null',payload))
    from brief import create
    create(out,facts,df,bool(reps))
    print(f'Validated {len(df)//7} lifecycle trials and {len(j)} timing forks. Open {out}/dashboard.html')

if __name__=='__main__': main()
