"""Reconcile runtime evidence with the randomized protocol before analysis."""
from pathlib import Path
import csv
import json
import random
from campaign import plan, summary
from study import conditions

def require(test,detail):
    if not test: raise ValueError(detail)

def design(root,facts,count,primary):
    profile=facts.get('profile')
    require(profile in ('extended','qualification'),'Unknown experiment profile')
    full=profile=='extended'
    require(not (primary and full),'Separate repetition must use the short protocol')
    keys=['warmup','measurements','iteration_ms','gc_wait_ms','load_wait_ms','allocation_mib']
    values=[5,8,1000,2000,5000,64] if full else [2,3,300,100,100,64]
    require([facts.get(k) for k in keys]==values,'Manifest differs from experiment profile')
    if primary:
        expected=[c for c in conditions() if c[2:]==('GENERATE',100,'G1','normal')]
        grid=[]
        for b in range(count):
            cells=expected.copy()
            random.Random(facts['seed']+b).shuffle(cells)
            grid.append(([],cells))
        return grid
    schedule=plan(count,facts['seed'])
    if (root/'schedule.json').exists():
        require(json.loads((root/'schedule.json').read_text())==json.loads(json.dumps(schedule)),
                'Saved order differs from reproducible schedule')
    return [([x[3] for x in schedule[i:i+48]],[x[3] for x in schedule[i+48:i+96]])
            for i in range(0,len(schedule),96)]

def verify_stages(folder,expected,df,columns,facts):
    meta=df[df.stage=='T0'].sort_values('order')
    require(list(meta[columns].itertuples(index=False,name=None))==expected,'Unexpected diagnostic order')
    events=folder/'gc_events.csv'
    if events.exists():
        with events.open() as f:
            using=[(int(r['order']),r['event'].split('Using ',1)[1].strip()) for r in csv.DictReader(f)
                   if 'Using ' in r['event']]
    else:
        using=[]
        for i in range(len(expected)):
            path=folder/f'{i}.gc.log'
            require(path.is_file(),'Missing collector log')
            using.extend((i,l.split('Using ',1)[1].strip()) for l in path.read_text().splitlines() if 'Using ' in l)
    collectors={'Z':'The Z Garbage Collector','G1':'G1','Serial':'Serial'}
    require(sorted(using)==[(i,collectors[c[4]]) for i,c in enumerate(expected)],'Collector log mismatch')
    wide=df.pivot(index='order',columns='stage',values='elapsed_ns')
    for source,target,window in [('T4','T5','gc_wait_ms'),('T5','T6','load_wait_ms')]:
        # JVM timer granularity can round a requested sleep down slightly.
        require(((wide[target]-wide[source])>=(facts[window]-1)*1_000_000).all(),'Short observation interval')

def verify_forks(folder,b,expected,full):
    saved=folder/'jmh_details.json'
    if saved.exists():
        raw=json.loads(saved.read_text())
    else:
        raw=[]
        for i in range(len(expected)):
            path=folder/f'{i}.json'
            require(path.is_file(),f'Missing JMH record {path.name}')
            result,=json.loads(path.read_text())
            raw.append(result)
    with (folder/'jmh.csv').open() as f:
        rows=list(csv.reader(f))[1:]
    require(len(raw)==len(rows)==len(expected),'Incorrect JMH detail count')
    for i,(cell,result,row) in enumerate(zip(expected,raw,rows,strict=True)):
        generated=summary(result,b,i,cell,full)
        require(row==[str(v) for v in generated],f'JMH summary mismatch in {folder.name}, order {i}')
        field='rawDataHistogram' if cell[1]=='sample' else 'rawData'
        samples=result['primaryMetric'].get(field,[])
        require(len(samples)==1 and len(samples[0])==result['measurementIterations'],
                'Missing JMH iteration data')
