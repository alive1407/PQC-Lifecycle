"""Negative controls for aggregate evidence validation."""
import shutil
from pathlib import Path
import tempfile
import unittest
import pandas as pd
from analyze import ROOT, interval, load

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/'data'
        shutil.copytree(ROOT/'evidence/qualification',self.root)
        self.path=self.root/'block-01'

    def test_archived(self):
        _,stages,jmh=load(self.root)
        self.assertEqual((len(stages),len(jmh)),(336,48))
        self.assertEqual(stages[stages.stage=='T3'].calls.sum(),61824)
    def test_missing_marker(self):
        (self.path/'COMPLETE').unlink()
        with self.assertRaises(ValueError): load(self.root)
    def test_wrong_unit(self):
        p=self.path/'jmh.csv'
        j=pd.read_csv(p)
        j.loc[0,'unit']='ns/op'
        j.to_csv(p,index=False)
        with self.assertRaises(ValueError): load(self.root)
    def test_no_pseudoreplication(self):
        self.assertEqual(interval([1.3]),[None,None])
        self.assertEqual(interval([2]*30),[2,2])
    def test_duplicate(self):
        p=self.path/'jmh.csv'
        j=pd.read_csv(p)
        j.loc[0]=j.loc[1]
        j.to_csv(p,index=False)
        with self.assertRaises(ValueError): load(self.root)

    def test_full_counting_with_synthetic_rows(self):
        # Counts only, with dummy values confined to a fresh TemporaryDirectory.
        # This is NOT evidence from JVM processes.
        from analyze import campaign_summary,CELL,PERF
        from campaign import plan
        import json
        rows=[]; times=[]
        for b,phase,i,cell in plan(30,27031):
            if phase=='timing':
                times.append(dict(block=b,**dict(zip(PERF,cell))))
            else:
                for k in range(7):
                    rows.append(dict(block=b,stage=f'T{k}',**dict(zip(CELL,cell)),
                                     calls=cell[3],heap_bytes=0,rss_kib=0,glibc_bytes=0,
                                     slots=0,open=0,submitted_bytes=0,submissions=0))
        facts={'expected_blocks':30,'profile':'extended'}
        diagnostics=pd.DataFrame(rows)
        forks=pd.DataFrame(times)
        campaign_summary(facts,diagnostics,forks,self.root)
        audit=json.loads((self.root/'coverage.json').read_text())
        self.assertEqual((audit['jmh_forks'],audit['lifecycle_jvms'],audit['checkpoints'],
                          audit['checked_calls']),(1440,1440,10080,1854720))
        coverage=pd.read_csv(self.root/'coverage.csv')
        self.assertEqual(len(coverage),96)
        self.assertEqual(set(coverage.processes),{30})
        with self.assertRaises(ValueError):
            campaign_summary(facts,diagnostics,forks.iloc[:-1],self.root)

if __name__=='__main__': unittest.main()
