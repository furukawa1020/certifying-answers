"""Check minimum audit cost versus all possible extensions on small interval tables."""
import itertools,random
from api import Request
from checks import nearest
from checks import cheapest

def test(n=250,deep=False):
    rng=random.Random(14562);exact=0;og=0;paid=0
    passed=0;start=0;nontrivial=0;ntrace=0;longest=0
    for case in range(n):
        nrow=rng.randint(2,4); k=rng.randrange(1,nrow+(not deep))
        widths=[0]*nrow
        for _ in range(6 if deep else 4):
            widths[rng.randrange(nrow)]+=1
        a=[Request(rng.randint(0,3),tuple(rng.randrange(3) for _ in range(w)),
            tuple(rng.randint(1,3) for _ in range(w))) for w in widths]
        if deep:
            a=[Request(1,tuple(2 for _ in range(w)),tuple(3 if rng.random()<.85 else 2 for _ in range(w))) for w in widths]
        cells=[(i,j) for i,w in enumerate(widths) for j in range(w)]
        tables=list(itertools.product(*(( (0,2) if deep else range(a[i].bounds[j]+1)) for i,j in cells)))
        subsets=[tuple(i for i in range(len(cells)) if 1<<i & mask) for mask in range(1<<len(cells))]
        def output(v):
            t=dict(zip(cells,v))
            W=set(sorted(range(nrow),key=lambda i:(max((t[i,j] for j in range(widths[i])),default=0)-a[i].base,i))[:k])
            Q={(i,j)for i,j in cells if i in W and t[i,j]>=a[i].thresholds[j]}
            return frozenset(W),frozenset(Q)
        outputs=[output(v) for v in tables]
        classes={}
        for s in subsets:
            for q,v in enumerate(tables):classes.setdefault((s,tuple(v[h]for h in s)),set()).add(q)
        cert={key:group for key,group in classes.items() if len({outputs[i] for i in group})==1}

        best=[min(len(s) for s in subsets if (s,tuple(v[h]for h in s)) in cert) for v in tables]
        unique={key for key,ids in cert.items() if len({best[q] for q in ids})==1}
        for (s,z),ids in cert.items():
            seen={cells[h]:x for h,x in zip(s,z)}
            start+=1
            for q in ids:
                W=outputs[q][0]
                values=dict(zip(cells,tables[q]))
                t=[[values[i,j] for j in range(w)] for i,w in enumerate(widths)]
                additions=cheapest(a,k,t,seen,W)
                path=nearest(a,k,dict(seen),W,lambda i,j:t[i][j])
                nmin=min(len(r)-len(s) for r in subsets if set(s)<=set(r) and (r,tuple(tables[q][h] for h in r)) in unique)
                assert nmin==len(additions)<=len(path),(a,k,t,seen,W,additions,nmin,path)
                for add in (additions,path):
                    assert set(add).isdisjoint(seen) and len(set(add))==len(add)
                    r=tuple(i for i,u in enumerate(cells) if u in add or u in seen)
                    assert (r,tuple(tables[q][h] for h in r)) in unique
                passed+=1;nontrivial+=bool(nmin);longest=max(longest,len(path))
                exact+=len(path)==nmin;og+=nmin;paid+=len(path)
    print(start,'sufficient starts,',passed,'transcript-realization pairs,',nontrivial,'nontrivial,',og,'minimum,',paid,'used,',exact,'optimal, longest',longest)
    return passed, nontrivial

if __name__=='__main__':test();test(50,True)
