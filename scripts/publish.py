"""Copy aggregate study evidence, excluding absolute runtime paths and raw logs."""
import csv, json, shutil,sys
from pathlib import Path
from analyze import load

def publish(root,out,primary):
    load(root,primary)
    out.mkdir(exist_ok=True,parents=True)
    shutil.copy(root/'manifest.json',out)
    for d in sorted(root.glob('block-*')):
        dest=out/d.name
        dest.mkdir(exist_ok=True)
        for name in ['stages.csv','COMPLETE']+([] if primary else ['jmh.csv']):
            shutil.copy(d/name,dest)
        events=[]
        for p in sorted(d.glob('*.gc.log')):
            for line in p.read_text().splitlines():
                if 'Using ' in line or 'System.gc()' in line:
                    events.append([p.name.split('.')[0],line])
        with (dest/'gc_events.csv').open('w') as f:
            writer=csv.writer(f)
            writer.writerow(['order','event'])
            writer.writerows(events)
        if primary: continue
        raw=[]
        for p in sorted(d.glob('[0-9]*.json'),key=lambda p:int(p.stem)):
            result,=json.loads(p.read_text())
            del result['jvm'],result['jvmArgs']
            raw.append(result)
        (dest/'jmh_details.json').write_text(json.dumps(raw,separators=(',',':'))+'\n')
        if (d/'COMPLETE').read_text().startswith('{'):
            from campaign import seal
            seal(dest/'COMPLETE',[dest/'jmh.csv',dest/'stages.csv',dest/'jmh_details.json'])

if __name__=='__main__': publish(Path(sys.argv[1]),Path(sys.argv[2]),'--repeat' in sys.argv)
