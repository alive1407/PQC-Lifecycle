"""Exhaustively check a small rotation model with anonymous, identical writers.

Run with Python 3.10 or newer. No external packages or cryptographic inputs.
Each transition advances one writer. A retiring reader can delay the close step
arbitrarily. We model no wall clock, exceptions, new owners or external clients.
"""
from collections import deque
from itertools import product
from pathlib import Path
from csv import DictWriter
import argparse
from math import comb

STEPS = ('acquire permit', 'allocate candidate', 'publish replacement',
         'finish old calls and close old version', 'finish writer')

def check(writers, slots, early):
    # waiting, admitted, candidate allocated, old draining, old closed, finished
    initial = (writers, 0, 0, 0, 0, 0)
    pending = deque([initial])
    reached = {initial}
    paths = {initial: ()}
    bad = []
    edges = 0
    while pending:
        state = pending.popleft()
        w, a, c, d, x, f = state
        permits = a + c + (0 if early else d + x)
        extra_slots = c + d
        assert sum(state) == writers and min(state) >= 0
        assert permits <= slots and extra_slots <= slots
        if not early:
            assert extra_slots <= permits
        for i, action in enumerate(STEPS):
            if not state[i]:
                continue
            if i == 0 and permits == slots:
                continue
            if i == 1 and extra_slots == slots:
                # Attempted allocation fails. It does not increase occupancy.
                bad.append(paths[state] + ('allocation refused',))
                continue
            nxt = list(state)
            nxt[i] -= 1
            nxt[i+1] += 1
            nxt = tuple(nxt)
            edges += 1
            if nxt not in reached:
                reached.add(nxt)
                pending.append(nxt)
                paths[nxt] = paths[state] + (action,)
    assert (0,0,0,0,0,writers) in reached
    assert bool(bad) == (early and writers > slots)
    if bad:
        assert len(bad[0]) == 2 * slots + 3
    if slots >= writers:
        assert len(reached) == comb(writers+5,5)
    return dict(writers=writers,slots=slots,release='publication' if early else 'closure',
                configurations=len(reached),permitted_edges=edges,refusal_states=len(bad),
                witness_steps=len(bad[0]) if bad else 0), (bad[0] if bad else ())

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv',type=Path,help='Write all configuration counts')
    args = parser.parse_args()
    results = []
    for n,h,e in product(range(1,9),range(1,9),(False,True)):
        row,path = check(n,h,e)
        results.append(row)
        if n==8 and h in (1,2,4,8):
            print(row)
        if (n,h,e)==(2,1,True):
            print('Two writers, one slot, early release:', ' -> '.join(path))
    assert len(results)==128
    print('64 parameter pairs, 2 policies. Pairs with a reachable full-registry refusal:')
    for mode in ['closure','publication']:
        print(mode, sum(r['refusal_states']>0 for r in results if r['release']==mode))
    if args.csv:
        with args.csv.open('w', newline='', encoding='utf-8') as f:
            w=DictWriter(f,fieldnames=list(results[0]),lineterminator='\n')
            w.writeheader()
            w.writerows(results)

if __name__=='__main__':
    main()
