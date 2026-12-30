import unittest
from study import conditions, validate

class Controls(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(stage=f'T{i}',calls=n,open=int(1<=i<=3),slots=int(1<=i<=3),
                          submissions=0,submitted_bytes=0,heap_bytes=42,rss_kib=52,
                          gc=0,glibc_bytes=1,elapsed_ns=i)
                     for i,n in enumerate([0,0,50,100,100,100,100])]

    def test_grid(self):
        self.assertEqual(len(set(conditions())),48)

    def test_closed_and_leaked(self):
        validate(self.rows,'HANDLE','GENERATE',100,'normal')
        self.rows[4]['slots'] = 1
        with self.assertRaises(ValueError):
            validate(self.rows,'HANDLE','GENERATE',100,'normal')

    def test_held(self):
        for r in self.rows[4:]:
            r.update(open=1,slots=1)
        validate(self.rows,'HANDLE','GENERATE',100,'held')
        self.rows[6]['slots']=0
        with self.assertRaises(ValueError):
            validate(self.rows,'HANDLE','GENERATE',100,'held')

    def test_traffic(self):
        for i,r in enumerate(self.rows):
            count = [0,1,52,102,102,102,102][i]
            r.update(slots=0,submissions=count,submitted_bytes=count*50)
        validate(self.rows,'BYTES','IMPORT',100,'normal')
        self.rows[-1]['submitted_bytes'] -= 1
        with self.assertRaises(ValueError):
            validate(self.rows,'BYTES','IMPORT',100,'normal')

if __name__=='__main__': unittest.main()
