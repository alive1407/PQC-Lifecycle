"""Execution coordinator. One JVM per condition. Never record keys or messages."""
import argparse
import csv
import itertools
import json
import os
from pathlib import Path
import platform
import random
import subprocess as sp
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BASE = ['java','--enable-native-access=ALL-UNNAMED',f'-Djava.library.path={ROOT}/build/native',
        '-Xms128m','-Xmx512m']
CLASSES = f'{ROOT}/build/classes/java/main'
ALG = ('SIGN','KEM')
BACK = ('MANAGED','BYTES','HANDLE')
THREADS = (1,4,16,64)
MODES = ('sample','thrpt')

def run(args, **kw):
    return sp.run(args, check=True, text=True, **kw)

def compile_jmh():
    dest = ROOT/'build/jmh'
    dest.mkdir(exist_ok=True)
    run(['javac','-cp',CLASSES+':.deps/*','-processorpath',
         '.deps/jmh-generator-annprocess-1.37.jar:.deps/jmh-core-1.37.jar',
         '-d',str(dest),'benchmarks/Operations.java'],cwd=ROOT)

def run_fork(folder,i,cell,full):
    t,m,a,b=cell
    warm, iters, dur = ('5','8','1s') if full else ('2','3','300ms')
    unit = 'us' if m=='sample' else 's'
    path = folder/f'{i}.json'
    with (folder/'jmh.log').open('a') as log:
        run(BASE+['-XX:+UseG1GC','-cp',f'{ROOT}/build/jmh:{CLASSES}:{ROOT}/.deps/*',
            'org.openjdk.jmh.Main','lab.pqc.Operations.operation','-f','1','-foe','true',
            '-wi',warm,'-w',dur,'-i',iters,'-r',dur,'-t',str(t),'-p','backend='+b,
            '-p','algorithm='+a,'-bm',m,'-tu',unit,'-rf','json','-rff',str(path)],
            cwd=folder,stdout=log,stderr=sp.STDOUT)
    return path

def timing(folder, block, full, rng):
    compile_jmh()
    cells = list(itertools.product(THREADS, MODES, ALG, BACK))
    rng.shuffle(cells)
    with (folder/'jmh.csv').open('x') as f:
        writer = csv.writer(f)
        writer.writerow('block order threads mode algorithm backend score unit p50_us p95_us iterations'.split())
        for i,(t,m,a,b) in enumerate(cells):
            print('JMH',block,i+1,'/',len(cells),t,m,a,b,flush=True)
            path=run_fork(folder,i,(t,m,a,b),full)
            result, = json.loads(path.read_text())
            metric = result['primaryMetric']
            p = metric['scorePercentiles'] if m=='sample' else {}
            writer.writerow([block,i,t,m,a,b,metric['score'],metric['scoreUnit'],
                             p.get('50.0',''),p.get('95.0',''),iters])
            f.flush()

def conditions():
    # Each tuple is (algorithm, backend, origin, operations, collector, exit).
    for a,b in itertools.product(ALG,BACK):
        for n in [1,100,10000]:
            yield a,b,'GENERATE',n,'G1','normal'
        yield a,b,'IMPORT',1,'G1','normal'
        for gc in ['Serial','Z']:
            yield a,b,'GENERATE',100,gc,'normal'
        for path in ['exception','held']:
            yield a,b,'GENERATE',1,'G1',path

def validate(rows,b,o,n,path):
    if len(rows)!=7: raise ValueError('Missing or duplicate stages')
    width = int(rows[3]['submitted_bytes'])//(n+1+int(o=='IMPORT'))
    if b=='BYTES' and not 0<width<=16384: raise ValueError('Invalid traffic')
    for i,r in enumerate(rows):
        calls = [0,0,n//2,n,n,n,n][i]
        opened = 1<=i<=3 or (path=='held' and i>=4)
        count = (int(i>=1 and o=='IMPORT')+int(i>=2)+calls) if b=='BYTES' else 0
        expected = dict(calls=calls,open=int(opened),slots=int(opened and b=='HANDLE'),
                        submissions=count,submitted_bytes=width*count)
        if r['stage']!=f'T{i}' or any(int(r[k])!=v for k,v in expected.items()):
            raise ValueError(f'Unexpected ownership, operation or transfer at T{i}')
        for k in ('gc','elapsed_ns','rss_kib','heap_bytes','glibc_bytes'):
            if int(r[k])<0 or (i and k in ('elapsed_ns','gc') and int(r[k])<int(rows[i-1][k])):
                raise ValueError(f'Invalid {k} at T{i}')

def lifecycle(folder,block,full,rng,primary=False):
    cells = [c for c in conditions() if not primary or c[2:]==("GENERATE",100,"G1","normal")]
    rng.shuffle(cells)
    base = [x.replace('/build/native','/build/native/diagnostic') for x in BASE]
    with tempfile.TemporaryDirectory() as td, (folder/'stages.csv').open('x') as f:
        fix=Path(td)/'test-fixtures'
        fix.mkdir(mode=0o700)
        for alg in ['ML-DSA-65','ML-KEM-768']:
            run(['openssl','genpkey','-provider','default','-algorithm',alg,
                 '-outform','DER','-out',str(fix/(alg+'.der'))])
        for i,cell in enumerate(cells):
            a,b,o,n,gc,path=cell
            print('Trial',block,i+1,'/',len(cells),*cell,flush=True)
            cmd=base+[f'-XX:+Use{gc}GC',f'-Xlog:gc:file={folder}/{i}.gc.log','-cp',
                f'{CLASSES}:{ROOT}/.deps/bcprov-jdk18on-1.87.jar','lab.pqc.Trial',
                b,a,o,str(n),path,str(full).lower()]
            with (folder/'trial.log').open('a') as log:
                output=run(cmd,stdout=sp.PIPE,stderr=log,cwd=td,timeout=600)
            rows=list(csv.DictReader(output.stdout.splitlines()))
            validate(rows,b,o,n,path)
            meta=dict(zip('block order algorithm backend origin operations collector path'.split(),[block,i,*cell]))
            if i==0:
                writer=csv.DictWriter(f,fieldnames=[*meta,*rows[0]])
                writer.writeheader()
            writer.writerows(meta|r for r in rows)
            f.flush()

def manifest(full,seed):
    def version(*args):
        return sp.check_output(args,stderr=sp.STDOUT,text=True).splitlines()[0]
    return dict(profile='extended' if full else 'qualification',seed=seed,
                platform=platform.freedesktop_os_release()['PRETTY_NAME'],kernel=platform.release(),
                machine=platform.machine(),cpus=len(os.sched_getaffinity(0)),
                cpu=next(l.split(':',1)[1].strip() for l in Path('/proc/cpuinfo').read_text().splitlines()
                         if l.startswith('model name')),python=platform.python_version(),
                java=version('java','-version'),openssl=version('openssl','version'),
                gcc=version('gcc','-dumpfullversion'),cmake=version('cmake','--version'),
                heap='128m..512m',warmup=5 if full else 2,measurements=8 if full else 3,
                iteration_ms=1000 if full else 300,gc_wait_ms=2000 if full else 100,
                load_wait_ms=5000 if full else 100,allocation_mib=64)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('--extended',action='store_true')
    parser.add_argument('--blocks',type=int,default=1)
    parser.add_argument('--seed',type=int,default=27031)
    args=parser.parse_args()
    if args.blocks<1: parser.error('Need at least one block')
    os.umask(0o077)
    root=args.output.resolve()
    root.mkdir(parents=True,exist_ok=False)
    (root/'manifest.json').write_text(json.dumps(manifest(args.extended,args.seed)|{'expected_blocks':args.blocks},indent=2))
    for block in range(1,args.blocks+1):
        folder=root/f'block-{block:02d}'
        folder.mkdir()
        rng=random.Random(args.seed+block-1)
        timing(folder,block,args.extended,rng)
        lifecycle(folder,block,args.extended,rng)
        (folder/'COMPLETE').write_text('48 forks + 48 seven-stage trials validated by runner\n')

if __name__=='__main__': main()
