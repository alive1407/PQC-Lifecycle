"""Campaign tests use archived short-profile data as a fixture. No new measurements."""
import csv
import json
from pathlib import Path
from shutil import copyfile
import tempfile
import unittest
from unittest.mock import patch
import campaign as c
from study import ROOT

class CampaignTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/'new'
        self.src=ROOT/'evidence/qualification/block-01'
    def test_design(self):
        p=c.plan(30,27031)
        self.assertEqual(len(p),2880)
        for phase in ['timing','lifecycle']:
            entries=[(i,b) for i,f,_,b in p if f==phase]
            self.assertEqual(len(set(entries)),1440)
            self.assertEqual(len(set(b for i,b in entries)),48)
            self.assertEqual(set(i for i,b in entries),set(range(1,31)))
        self.assertEqual(p,c.plan(30,27031))
        self.assertNotEqual(p[0][3],p[96][3])
    def test_raw_matches_archive(self):
        p=c.plan(1,27031)
        raw=json.loads((self.src/'jmh_details.json').read_text())
        with (self.src/'jmh.csv').open() as f:
            for row,(_,_,index,cell),result in zip(csv.reader(list(f)[1:]),p[:48],raw,strict=True):
                parsed=c.summary(result,1,index,cell,False)
                self.assertEqual([str(x) for x in parsed],row)
        for key,value in [('forks',2),('measurementTime','1 s'),('threads',999)]:
            bad=dict(raw[0]); bad[key]=value
            with self.assertRaises(ValueError): c.summary(bad,1,0,p[0][3],False)
        with self.assertRaises(ValueError): c.summary(raw[0],1,0,p[0][3],True)
    def test_seal(self):
        self.root.mkdir()
        a=self.root/'a'
        a.write_text('1')
        c.seal(self.root/'done',[a])
        self.assertTrue(c.verified(self.root/'done',[a]))
        a.write_text('2')
        with self.assertRaises(ValueError): c.verified(self.root/'done',[a])
    def test_resume_config(self):
        c.initialize(self.root,{'expected_blocks':30,'seed':1},False)
        c.initialize(self.root,{'expected_blocks':30,'seed':1},True)
        with self.assertRaises(ValueError): c.initialize(self.root,{'expected_blocks':30,'seed':2},True)
        with self.assertRaises(FileExistsError): c.initialize(self.root,{'expected_blocks':30,'seed':1},False)
    def test_interruption(self):
        raw=json.loads((self.src/'jmh_details.json').read_text())
        calls=[]
        runs=[]
        parse=c.summary
        def fork(folder,i,cell,full):
            calls.append(i)
            file=folder/f'{i}.json'
            if len(calls)==3:
                file.write_text('interrupted')
                raise InterruptedError
            file.write_text(json.dumps([raw[i]]))
        def trial(folder,b,full,rng):
            runs.append(b)
            if len(runs)==1:
                (folder/'stages.csv').write_text('incomplete')
                raise InterruptedError
            copyfile(self.src/'stages.csv',folder/'stages.csv')
        with patch.object(c.s,'manifest',return_value={'test_only':True}), \
             patch.object(c,'fingerprint',return_value='mock'), \
             patch.object(c.s,'compile_jmh'), patch.object(c.s,'run_fork',side_effect=fork), \
             patch.object(c,'summary',side_effect=lambda *a: parse(*a,extended=False)), \
             patch.object(c.s,'lifecycle',side_effect=trial), patch.object(c.subprocess,'run') as report:
            with self.assertRaises(InterruptedError): c.execute(self.root,1,27031,False)
            self.assertIn('2/48 JMH',c.progress(self.root))
            with self.assertRaises(InterruptedError): c.execute(self.root,1,27031,True)
            self.assertIn('48/48 JMH',c.progress(self.root))
            report.assert_not_called()
            self.assertFalse((self.root.parent/'FINISHED').exists())
            c.execute(self.root,1,27031,True)
            self.assertEqual(calls,[0,1,2]+list(range(2,48)))
            self.assertEqual(len(list((self.root/'interrupted').iterdir())),2)
            self.assertTrue((self.root.parent/'FINISHED').exists())
            c.execute(self.root,1,27031,True)
            self.assertEqual(len(calls),49)
            self.assertEqual(runs,[1,1])
            (self.root/'block-01/0.json').write_text('changed')
            with self.assertRaises(ValueError): c.execute(self.root,1,27031,True)
if __name__=='__main__': unittest.main()
