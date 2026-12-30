"""Live demonstration. Independent JVM and checked batch for each owner."""
import csv
import os
from pathlib import Path
import subprocess
import tempfile
from study import BASE,ROOT,CLASSES,BACK,validate

def live():
    os.umask(0o077)
    args=[x.replace('/build/native','/build/native/diagnostic') for x in BASE]
    args+=['-XX:+UseG1GC','-cp',f'{CLASSES}:{ROOT}/.deps/bcprov-jdk18on-1.87.jar','lab.pqc.Trial']
    print('ML-KEM-768   |  100 checked decapsulations per JVM',flush=True)
    print('Owner     Exit       DER transfers   Bytes in   Slots T1 / T4 / T6',flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        for b,path in [(b,'normal') for b in BACK]+[('HANDLE','held')]:
            result=subprocess.run(args+[b,'KEM','GENERATE','100',path,'false'],check=True,
                cwd=tmp,capture_output=True,text=True,timeout=90)
            rows=list(csv.DictReader(result.stdout.splitlines()))
            validate(rows,b,'GENERATE',100,path)
            r=rows[3]
            slots=' / '.join(rows[i]['slots'] for i in (1,4,6))
            print(f"{b:9} {path:9} {r['submissions']:>13} {int(r['submitted_bytes']):>10,}   {slots}",flush=True)
    print('Held control closed after T6. These are transfer counts and slot states only.')

if __name__=='__main__': live()
