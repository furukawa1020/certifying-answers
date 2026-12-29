"""Independent direct minimization using exact continuous order types.

All bases, caps and thresholds in these tests are integers. For M positions,
replace the nonzero fractional parts of scores, in increasing distinct order,
by 1/(M+1), ..., d/(M+1). This preserves every comparison between priorities
and every flag, including comparisons after replacing any subset by 0 or cap.
Consequently the grid is exact for the continuous family on each tested policy.
"""
from itertools import product
from collections import defaultdict,Counter
from operator import itemgetter
from dataclasses import dataclass
import json
from universal import Public,plan,checklist

@dataclass(frozen=True)
class Instance:
    widths:tuple
    bases:tuple
    quota:int
    caps:tuple
    thresholds:tuple

def instances():
    # All positive integer caps {1,2}, thresholds {1,2,3} on three entries.
    # Every nonconstant normalized pair of base offsets as well as the tie case.
    for w in [(1,2),(2,1)]:
        for caps in product((1,2),repeat=3):
            for th in product((1,2,3),repeat=3):
                for b in [(0,0),(1,0),(0,1)]:
                    yield Instance(w,b,1,caps,th)
    # Three-way ties, nonadjacent candidate IDs and flag-dependent endpoints.
    for w in [(1,1,1),(0,2,1),(2,0,1),(1,2,0)]:
        for b in product((0,1),repeat=3):
            if min(b):continue
            for th in product((1,2),repeat=3):
                for k in (1,2,3):
                    yield Instance(w,b,k,(1,1,1),th)
    # Covers nontrivial category partitions and coordinates fixed at zero.
    for w in [(1,3),(3,1),(2,2),(1,2,1),(1,1,2)]:
        for b in product((0,1),repeat=len(w)):
            if min(b):continue
            for cap in [(1,)*4,(1,0,2,1)]:
                for th in [(1,)*4,(2,)*4,(2,1,1,2)]:
                    for k in range(1,len(w)):
                        yield Instance(w,b,k,cap,th)
    for b in [(0,0),(0,1)]:
        for k in (1,2):
            yield Instance((0,0),b,k,(),())

def partitions(n,seq=()):
    if n==len(seq):
        yield seq
    else:
        for g in range(max(seq,default=-1)+2):
            yield from partitions(n,seq+(g,))

def test(P,c):
    m=sum(P.widths)
    n=len(P.widths)
    d=m+1
    cap=[d*u for u in P.caps]
    th=[d*t for t in P.thresholds]
    b=[d*v for v in P.bases]
    offsets=[sum(P.widths[:i]) for i in range(n)]
    ranges=[slice(o,o+w) for o,w in zip(offsets,P.widths)]
    rows=[Public(b[i],cap[sl],th[sl]) for i,sl in enumerate(ranges)]
    layouts=list(product(*(list(partitions(w)) for w in P.widths)))
    positive=sum(1<<j for j,u in enumerate(cap) if u>0)
    masks=[mask for mask in range(1<<m) if mask&positive==mask]
    codes=[]
    for parts in layouts:
        # Distinct (candidate,category) pairs get distinct bit positions.
        bits=[1<<(o+g) for o,labels in zip(offsets,parts) for g in labels]
        codes.append({mask:sum(set(bits[j] for j in range(m) if mask>>j&1)) for mask in masks})
    # First calculate the exact output for every continuous order type.
    truth={}
    by_answer=defaultdict(list)
    ties=set()
    for x in product(*(range(u+1) for u in cap)):
        values=[b[i]-max(x[sl],default=0) for i,sl in enumerate(ranges)]
        order=sorted(range(n),key=values.__getitem__,reverse=True)
        winners=tuple(sorted(order[:P.quota]))
        out=tuple((i,tuple(j for j,v in enumerate(x[ranges[i]]) if v>=th[offsets[i]+j]))
                  for i in winners)
        if P.quota<n and values[order[P.quota-1]]==values[order[P.quota]]:
            ties.add(out)
        truth[x]=out
        by_answer[out].append(x)
    c['policies']+=1
    c['families']+=len(by_answer)
    c['families_with_cutoff_tie']+=len(ties)
    c['gridded_tables']+=len(truth)
    c['inspected_subsets']+=len(masks)*len(truth)
    # A projection is sufficient if every grid completion has the same output.
    # Endpoints of all unchecked scores are included for each projection.
    valid=defaultdict(list)
    for mask in masks:
        observe=tuple(j for j in range(m) if mask>>j&1)
        getter=itemgetter(*observe) if observe else (lambda _:None)
        mono={}
        for x,y in truth.items():
            key=getter(x)
            if mono.setdefault(key,y)!=y:
                mono[key]=None
        for x,y in truth.items():
            if mono[getter(x)] is not None:
                valid[x].append(mask)
    for y,tables in by_answer.items():
        result=dict(y)
        forced=plan(rows,result)
        c['nontrivial_families']+=len(tables)>1
        c['families_with_flags']+=any(result.values())
        c['partition_families']+=len(layouts)
        all_costs=[]
        for parts,code in zip(layouts,codes):
            # Intersect attainable truthful logs, minimizing the maximum
            # across tables of the least private checks giving that log.
            intersection=None
            reference=None
            for x in tables:
                costs={}
                for mask in valid[x]:
                    g=code[mask]
                    costs[g]=min(costs.get(g,m+1),mask.bit_count())
                if intersection is None:
                    intersection=costs
                else:
                    intersection={g:max(cost,costs[g]) for g,cost in intersection.items() if g in costs}
                checks=checklist(forced,result,[x[sl] for sl in ranges],parts)
                read=sum(1<<(o+j) for o,items in zip(offsets,checks) for j in items)
                assert read in valid[x],(P,y,x,forced,checks,valid[x],parts)
                record=(read.bit_count(),code[read])
                if reference is None:reference=record
                assert record==reference
            assert reference[0]==min(intersection.values()),(P,y,forced,reference,parts,intersection)
            assert all(g&reference[1]==reference[1] for g in intersection)
            all_costs.append(reference[0])
        c['concrete_certificates']+=len(tables)*len(layouts)
        c['strict_increase_families']+=max(all_costs)>min(all_costs)

if __name__=='__main__':
    assert __debug__
    counters=Counter(mismatches=0)
    for p in instances(): test(p,counters)
    print(json.dumps(counters,indent=2,sort_keys=True))
