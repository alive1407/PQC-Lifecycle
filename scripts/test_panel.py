import unittest
from panel_report import *
from pressure import aggregate
class TestPanel(unittest.TestCase):
    def setUp(self):
        self.base=ROOT/'evidence'
        self.fit=costs(sealed(self.base/'sessions/calibration.csv'))
        self.block=sealed(self.base/'sessions/block-01.csv')
    def test_actual_block(self):
        check_block(self.block,1,self.fit)
    def test_missing(self):
        with self.assertRaises(ValueError):check_block(self.block[:-1],1,self.fit)
    def test_proxy(self):
        self.block[0]['backend']='INVALID'
        with self.assertRaises(ValueError):check_block(self.block,1,self.fit)
    def test_timing(self):
        self.block[1]['latency_ns']='-1'
        with self.assertRaises(ValueError):check_block(self.block,1,self.fit)
    def test_calibration(self):
        with self.assertRaises(ValueError):costs(read(self.base/'sessions/calibration.csv')[1:])
    def test_stale(self):
        r=read(self.base/'rotations.csv')
        r[12]['stale_denied']='0'
        with self.assertRaises(ValueError):rotations(r,self.fit)
    def test_unbalanced(self):
        r=read(self.base/'capacity.csv');r[2]['reserve']='31'
        with self.assertRaises(ValueError):aggregate(r)
    def test_outcome(self):
        r=read(self.base/'capacity.csv')
        next(x for x in r if x['mode']=='DIRECT')['rejections']='100'
        with self.assertRaises(ValueError):aggregate(r)
if __name__=='__main__':unittest.main()
