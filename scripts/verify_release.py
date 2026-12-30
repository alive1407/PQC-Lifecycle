"""Read-only integrity check for the source archive and the bundled paper evidence."""
from pathlib import Path
import hashlib
import sys
import tempfile
import subprocess
from zipfile import ZipFile
from study import ROOT

def verify(root):
    verified=set()
    for line in (root/'SHA256SUMS').read_text().splitlines():
        sha,name=line.split('  ',1)
        file=(root/name).resolve()
        if not file.is_relative_to(root) or name in verified or not file.is_file():
            raise ValueError('Invalid or missing file in archive')
        if hashlib.sha256(file.read_bytes()).hexdigest()!=sha:
            raise ValueError(f'Archive content differs for {name}')
        verified.add(name)
    print('Verified source and artifact hashes:',len(verified))
    with tempfile.TemporaryDirectory() as work:
        out=Path(work)
        subprocess.run([sys.executable,str(root/'scripts/analyze.py'),str(root/'evidence/qualification'),
                        '--repeat',str(root/'evidence/repeat'),'--out',str(out)],check=True)
        for f in [root/'demo.html',*(root/'evidence/summary').glob('*.csv')]:
            name='dashboard.html' if f.name=='demo.html' else f.name
            if (out/name).read_bytes()!=f.read_bytes():
                raise ValueError(f'Historical replay differs for {name}')
        with ZipFile(out/'results.zip') as z:
            for line in z.read('results/SHA256SUMS').decode().splitlines():
                sha,name=line.split('  ',1)
                if hashlib.sha256(z.read('results/'+name)).hexdigest()!=sha:
                    raise ValueError('Summary package checksum mismatch')
    print('Historical data replayed and validated. This check does not launch a new cohort.')
    from verify_panel import verify as verify_panel
    verify_panel()

if __name__=='__main__': verify(ROOT)
