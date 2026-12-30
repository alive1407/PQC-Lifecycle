"""Recompute capacity totals from the paired raw bursts."""
from collections import defaultdict
from statistics import median
from itertools import product
def aggregate(rows):
    modes=['DIRECT','RETRY','BUDGET']
    if len(rows)==0 or len(rows)%12: raise ValueError('Incomplete pressure study')
    groups=defaultdict(list)
    seen=set()
    for j,r in enumerate(rows):
        v={k:int(x) for k,x in r.items() if k!='mode'}
        key=v['block'],v['reserve'],r['mode']
        h=v['reserve']
        if (v['block']!=j//12+1 or v['order']!=j%12 or key in seen or h not in [1,2,4,8]
            or r['mode'] not in modes or v['verified']!=8 or v['requested']!=8
            or not 0<=v['completed']<=8 or v['rejections']<0 or v['owners']!=256-h
            or not 256-h<=v['sample_slots']<=256 or not 0<v['held_us']<=v['total_us']):
            raise ValueError('Invalid capacity trial')
        if r['mode']=='DIRECT' and v['rejections']!=8-v['completed']:
            raise ValueError('Missing direct outcome')
        seen.add(key)
        groups[h,r['mode']].append(v)
    return [dict(reserve=h,mode=m,bursts=len(g),requested=sum(r['requested'] for r in g),
                 completed=sum(r['completed'] for r in g),rejections=sum(r['rejections'] for r in g),
                 median_ms=median(r['total_us'] for r in g)/1000)
            for h,m in product([1,2,4,8],modes) for g in [groups[h,m]]]
