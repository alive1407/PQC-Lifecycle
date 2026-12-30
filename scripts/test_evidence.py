"""Trace-to-publication tests. All altered traces are isolated in temp storage."""
import csv
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from analyze import load, ROOT

class Integrity(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/'test'
        shutil.copytree(ROOT/'evidence/qualification',self.root)
        self.d=self.root/'block-01'

    def test_profile_mismatch(self):
        f=self.root/'manifest.json'
        m=json.loads(f.read_text())
        m['profile']='extended'
        f.write_text(json.dumps(m))
        with self.assertRaises(ValueError): load(self.root)

    def test_misreported_median(self):
        f=self.d/'jmh.csv'
        with f.open() as inp: rows=list(csv.reader(inp))
        row=next(r for r in rows if r[3]=='sample')
        row[8]=str(float(row[8])/2)
        with f.open('w') as out: csv.writer(out).writerows(rows)
        with self.assertRaises(ValueError): load(self.root)

    def test_missing_raw_iteration(self):
        f=self.d/'jmh_details.json'
        j=json.loads(f.read_text())
        next(r for r in j if r['mode']=='thrpt')['primaryMetric']['rawData'][0].pop()
        f.write_text(json.dumps(j))
        with self.assertRaises(ValueError): load(self.root)

    def test_missing_raw(self):
        (self.d/'jmh_details.json').unlink()
        with self.assertRaises(ValueError): load(self.root)

    def test_order(self):
        f=self.d/'stages.csv'
        with f.open() as inp: rows=list(csv.reader(inp))
        for r in rows[1:15]: r[1]=str(1-int(r[1]))
        with f.open('w') as out: csv.writer(out).writerows(rows)
        with self.assertRaises(ValueError): load(self.root)

    def test_bad_collector(self):
        f=self.d/'gc_events.csv'
        f.write_text(f.read_text().replace('Using G1','Using Serial'))
        with self.assertRaises(ValueError): load(self.root)

    def test_repeat_accepted(self):
        _,d,_=load(ROOT/'evidence/repeat',True)
        self.assertEqual(len(d),1260)

if __name__=='__main__': unittest.main()
