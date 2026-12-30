"""Separate 30-block reproduction of the six G1 100-operation conditions."""
from study import lifecycle,manifest
from pathlib import Path
import json,os,random,sys

def main(root):
    os.umask(0o077)
    root.mkdir(parents=True,exist_ok=False)
    (root/'manifest.json').write_text(json.dumps(manifest(False,54031),indent=2))
    for i in range(30):
        block=root/f'block-{i+1:02d}'
        block.mkdir()
        lifecycle(block,i+1,False,random.Random(54031+i),True)
        (block/'COMPLETE').write_text('Six primary conditions\n')

if __name__=='__main__': main(Path(sys.argv[1]).resolve())
