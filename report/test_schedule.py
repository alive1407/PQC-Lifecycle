"""Cross-check the counting model against a second, labeled enumeration."""
import unittest
from collections import deque
from check_schedule import check

def labeled(n,h,early):
    # A writer index stays fixed. The sets contain concrete owner indices.
    start=(0,)*n
    reached={start}
    q=deque([(start,0)])
    states=set()
    unsafe=set()
    earliest=None
    while q:
        pos,length=q.popleft()
        key=tuple(sorted(pos))
        states.add(key)
        held={i for i,phase in enumerate(pos) if 1<=phase<(3 if early else 5)}
        occupied={i for i,phase in enumerate(pos) if phase in (2,3)}
        for i,phase in enumerate(pos):
            if phase==5 or (phase==0 and len(held)==h):
                continue
            if phase==1 and len(occupied)==h:
                unsafe.add(key)
                if earliest is None:
                    earliest=length+1
                continue
            new=pos[:i]+(phase+1,)+pos[i+1:]
            if new not in reached:
                reached.add(new)
                q.append((new,length+1))
    return len(states),len(unsafe),earliest or 0

class ScheduleTests(unittest.TestCase):
    def test_labeled_counts(self):
        for n in range(1,6):
            for h in range(1,6):
                for early in (False,True):
                    with self.subTest(n=n,h=h,early=early):
                        r,_=check(n,h,early)
                        self.assertEqual(labeled(n,h,early),
                            (r['configurations'],r['refusal_states'],r['witness_steps']))

    def test_smallest_witness(self):
        _,path=check(2,1,True)
        self.assertEqual(path,('acquire permit','allocate candidate','publish replacement',
                               'acquire permit','allocation refused'))
        self.assertEqual(check(2,1,False)[1],())

    def test_full_grid(self):
        for early in (True,False):
            for n in range(1,9):
                for h in range(1,9):
                    r,_=check(n,h,early)
                    self.assertEqual(r['refusal_states']>0,early and n>h)
                    self.assertEqual(r['witness_steps'],2*h+3 if early and n>h else 0)

if __name__=='__main__':
    unittest.main()
