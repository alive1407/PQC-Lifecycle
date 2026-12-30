"""Exercise a full reporting handoff using the unchanged archived qualification run."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
from study import ROOT

class Handoff(unittest.TestCase):
    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            subprocess.run([sys.executable,str(ROOT/'scripts/analyze.py'),str(ROOT/'evidence/qualification'),
                            '--out',tmp,'--repeat',str(ROOT/'evidence/repeat')],check=True)
            self.assertEqual((out/'dashboard.html').read_bytes(),(ROOT/'demo.html').read_bytes())
            for old in (ROOT/'evidence/summary').glob('*.csv'):
                self.assertEqual(old.read_bytes(),(out/old.name).read_bytes())
            with zipfile.ZipFile(out/'results.zip') as z:
                names=set(z.namelist())
                self.assertIn('results/results.html',names)
                self.assertIn('results/paired_differences.csv',names)
                self.assertIn('results/repeat_medians.csv',names)
                self.assertEqual(len(names),12)
                sums=z.read('results/SHA256SUMS').decode().splitlines()
                for line in sums:
                    sha,name=line.split('  ',1)
                    self.assertEqual(hashlib.sha256(z.read('results/'+name)).hexdigest(),sha)
                audit=json.loads(z.read('results/coverage.json'))
                self.assertFalse(audit['full_30'])
                self.assertEqual(audit['lifecycle_jvms'],48)
                self.assertEqual(audit['checked_calls'],61824)
                report=z.read('results/results.html').decode()
                self.assertIn('Qualification study · 1 block',report)
                self.assertIn('61,824',report)
                self.assertIn('413,898',report)
                self.assertIn('252,298',report)
                self.assertNotIn('<!--PAGES-->',report)

if __name__=='__main__': unittest.main()
