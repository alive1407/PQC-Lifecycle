"""Checkpointed extended experiment. Only counters and public timings are retained."""
import argparse
import csv
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import time
import study as s

HEADER='block order threads mode algorithm backend score unit p50_us p95_us iterations'.split()

def plan(blocks,seed):
    result=[]
    for block in range(1,blocks+1):
        rng=random.Random(seed+block-1)
        for phase,cells in [('timing',list(itertools.product(s.THREADS,s.MODES,s.ALG,s.BACK))),
                            ('lifecycle',list(s.conditions()))]:
            rng.shuffle(cells)
            result.extend((block,phase,i,cell) for i,cell in enumerate(cells))
    return result

def summary(r,block,index,cell,extended=True):
    threads,mode,algorithm,backend=cell
    duration='1 s' if extended else '300 ms'
    expected=dict(threads=threads,mode=mode,forks=1,jmhVersion='1.37',
        params=dict(algorithm=algorithm,backend=backend),benchmark='lab.pqc.Operations.operation',
        warmupIterations=5 if extended else 2,measurementIterations=8 if extended else 3,
        measurementTime=duration,warmupTime=duration)
    if any(r.get(k)!=v for k,v in expected.items()):
        raise ValueError(f'Unexpected JMH configuration in block {block}, cell {index}')
    metric=r['primaryMetric']
    sample=mode=='sample'
    unit='us/op' if sample else 'ops/s'
    p=metric['scorePercentiles'] if sample else {}
    if metric['scoreUnit']!=unit or not math.isfinite(metric['score']) or metric['score']<=0:
        raise ValueError('Invalid JMH result')
    if sample and not 0<p['50.0']<=p['95.0']<math.inf:
        raise ValueError('Unusable sample percentiles')
    return [block,index,*cell,metric['score'],unit,p.get('50.0',''),p.get('95.0',''),r['measurementIterations']]

def atomic(path,content):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(content)
    tmp.replace(path)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def seal(marker,files):
    atomic(marker,json.dumps({x.name:digest(x) for x in files},sort_keys=True)+'\n')

def verified(marker,files):
    if not marker.is_file(): return False
    if json.loads(marker.read_text())!={x.name:digest(x) for x in files}:
        raise ValueError(f'Integrity mismatch at {marker}')
    return True

def initialize(root,facts,resume):
    manifest=root/'manifest.json'
    if resume:
        if json.loads(manifest.read_text())!=facts:
            raise ValueError('Host, runtime, experiment plan or build changed. Use a new directory.')
    else:
        root.mkdir(parents=True,exist_ok=False)
        atomic(manifest,json.dumps(facts,indent=2)+'\n')

def fingerprint():
    files=[s.ROOT/'build/native/libpqc.so',s.ROOT/'build/native/diagnostic/libpqc.so',
           s.ROOT/'scripts/study.py',s.ROOT/'scripts/campaign.py',s.ROOT/'benchmarks/Operations.java']
    files+=sorted((s.ROOT/'build/classes/java/main').rglob('*.class'))
    files+=sorted((s.ROOT/'.deps').glob('*.jar'))
    return hashlib.sha256(''.join(digest(p) for p in files).encode()).hexdigest()

def progress(root):
    facts=json.loads((root/'manifest.json').read_text())
    n=facts['expected_blocks']
    done=timed=trials=0
    for b in range(1,n+1):
        folder=root/f'block-{b:02d}'
        done+=int((folder/'COMPLETE').is_file())
        timed+=len(list(folder.glob('fork-*.ok')))
        if (folder/'stages.csv').exists():
            with (folder/'stages.csv').open() as f:
                trials+=sum(r.get('stage')=='T6' for r in csv.DictReader(f))
    return f'{done}/{n} blocks sealed | {timed}/{48*n} JMH forks sealed | {trials}/{48*n} T6 records'

def preserve(root,folder,files):
    existing=[x for x in files if x.exists()]
    if not existing: return
    dest=root/'interrupted'/f'{folder.name}-{time.time_ns()}'
    dest.mkdir(parents=True)
    for path in existing: shutil.move(path,dest/path.name)

def execute(root,blocks,seed,resume):
    facts=s.manifest(True,seed)|dict(expected_blocks=blocks,build_sha256=fingerprint())
    initialize(root,facts,resume)
    schedule=plan(blocks,seed)
    text=json.dumps(schedule,separators=(',',':'))+'\n'
    if resume and (root/'schedule.json').read_text()!=text: raise ValueError('Schedule changed')
    atomic(root/'schedule.json',text)
    s.compile_jmh()
    for b in range(1,blocks+1):
        folder=root/f'block-{b:02d}'
        folder.mkdir(exist_ok=True)
        cells=schedule[(b-1)*96:b*96]
        files=[folder/'jmh.csv',folder/'stages.csv',*[folder/f'{i}.json' for i in range(48)]]
        if verified(folder/'COMPLETE',files): continue
        tmp=folder/'jmh.partial'
        with tmp.open('w') as f:
            writer=csv.writer(f)
            writer.writerow(HEADER)
            for _,_,i,cell in cells[:48]:
                path=folder/f'{i}.json'
                ok=folder/f'fork-{i}.ok'
                saved=verified(ok,[path])
                if not saved:
                    preserve(root,folder,[path])
                    print('JMH',b,i+1,'/ 48',*cell,flush=True)
                    s.run_fork(folder,i,cell,True)
                result,=json.loads(path.read_text())
                writer.writerow(summary(result,b,i,cell))
                f.flush()
                if not saved: seal(ok,[path])
        tmp.replace(folder/'jmh.csv')
        # Restart the entire interrupted lifecycle phase, so all imports use
        # the same new fixture per algorithm. Never persist fixture data.
        preserve(root,folder,[folder/'stages.csv',folder/'trial.log',*folder.glob('*.gc.log')])
        rng=random.Random(seed+b-1)
        rng.shuffle(list(range(48)))
        s.lifecycle(folder,b,True,rng)
        with (folder/'stages.csv').open() as f:
            records=list(csv.DictReader(f))
        if len(records)!=336: raise ValueError('Incomplete lifecycle block')
        for _,_,i,(a,backend,o,n,g,p) in cells[48:]:
            batch=records[i*7:i*7+7]
            for r in batch:
                if (int(r['block']),int(r['order']),r['algorithm'],r['backend'],r['origin'],
                    int(r['operations']),r['collector'],r['path'])!=(b,i,a,backend,o,n,g,p):
                    raise ValueError('Lifecycle cells out of order')
            s.validate(batch,backend,o,n,p)
        seal(folder/'COMPLETE',files)
        print(progress(root),flush=True)
    subprocess.run([sys.executable,str(s.ROOT/'scripts/analyze.py'),str(root),
                    '--out',str(root.parent/'report')],check=True)
    atomic(root.parent/'FINISHED',progress(root)+'\n')

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('root',type=Path)
    ap.add_argument('--blocks',type=int,default=30)
    ap.add_argument('--seed',type=int,default=27031)
    ap.add_argument('--resume',action='store_true')
    ap.add_argument('--status',action='store_true')
    args=ap.parse_args()
    root=args.root.resolve()
    if args.status:
        print(progress(root))
        return
    os.umask(0o077)
    if args.resume:
        facts=json.loads((root/'manifest.json').read_text())
        args.blocks=facts['expected_blocks']
        args.seed=facts['seed']
    if args.blocks<1: ap.error('blocks must be positive')
    execute(root,args.blocks,args.seed,args.resume)

if __name__=='__main__': main()
