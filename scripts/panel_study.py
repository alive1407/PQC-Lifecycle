"""Collect independent randomized process blocks. Never accept partial CSV files."""
import csv,hashlib,os,json,subprocess,sys,time
from pathlib import Path
from study import BASE,CLASSES,ROOT,manifest

JAVA=BASE+['-XX:+UseG1GC','-cp',CLASSES+':'+str(ROOT/'.deps/bcprov-jdk18on-1.87.jar')]
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def run(out,count):
    if not 1<=count<=100: raise ValueError('Choose 1..100 independent blocks')
    os.umask(0o077)
    out.mkdir(parents=True,exist_ok=True)
    src=ROOT/'src/main/java/lab/pqc'
    inputs=sorted(src.glob('*.java'))+sorted((ROOT/'native').glob('*.[ch]'))+[Path(__file__), ROOT/'dependencies.sha256']
    facts={k:v for k,v in manifest(False,91991).items() if k in ('platform','kernel','cpu','cpus','java','openssl','gcc','cmake','machine','python','heap','seed')}
    facts.update(profile='session-v1',blocks=count,source_hashes={p.name:sha(p) for p in inputs},
                 binary_hash=sha(ROOT/'build/native/libpqc.so'),bc_hash=sha(ROOT/'.deps/bcprov-jdk18on-1.87.jar'))
    meta=out/'environment.json'
    if meta.exists() and json.loads(meta.read_text())!=facts: raise ValueError('Study environment changed')
    meta.write_text(json.dumps(facts,indent=2)+'\n')
    for i in range(count+1):
        path=out/('calibration.csv' if i==0 else f'block-{i:02d}.csv')
        seal=path.with_suffix('.sha256')
        if seal.exists():
            if sha(path)!=seal.read_text().strip(): raise ValueError('Changed record')
            continue
        tmp=path.with_suffix('.partial')
        begin=time.monotonic()
        with tmp.open('w') as stream:
            subprocess.run(JAVA+['lab.pqc.PanelStudy',str(i)]+([str(out/'calibration.csv')] if i else []),
                           check=True,stdout=stream,timeout=300)
        with tmp.open() as f: rows=list(csv.DictReader(f))
        if len(rows)!=(96 if i else 132): raise ValueError('Incomplete output')
        tmp.replace(path)
        seal.write_text(sha(path)+'\n')
        print(f'Sealed {path.name} in {time.monotonic()-begin:.1f}s',flush=True)
if __name__=='__main__': run(Path(sys.argv[1]).resolve(),int(sys.argv[2]))
