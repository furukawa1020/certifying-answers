"""Compare the two observed-cost endpoints with complete finite-table enumeration."""
import itertools,random
from api import Request
from checks import interval

def test(n=60):
    rng=random.Random(380)
    passed=0
    for case in range(n):
        nrow=rng.randint(2,4); k=rng.randrange(1,nrow+1)
        widths=[0]*nrow
        for _ in range(4):
            widths[rng.randrange(nrow)]+=1
        a=[Request(rng.randint(0,3),tuple(rng.randrange(3) for _ in range(w)),
            tuple(rng.randint(1,3) for _ in range(w))) for w in widths]
        cells=[(i,j) for i,w in enumerate(widths) for j in range(w)]
        tables=list(itertools.product(*(range(a[i].bounds[j]+1) for i,j in cells)))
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
        for c in ([[1]*w for w in widths],[[rng.randint(1,5) for j in range(w)]for w in widths]):
            prices={s:sum(c[cells[h][0]][cells[h][1]]for h in s)for s in subsets}
            best=[min(prices[s] for s in subsets if (s,tuple(v[h]for h in s)) in cert) for v in tables]
            for (s,z),ids in cert.items():
                seen={cells[h]:x for h,x in zip(s,z)}
                q=min(ids);W=outputs[q][0]
                lo,hi,U=interval(a,k,c,seen,W)
                assert lo==min(best[x] for x in ids)
                assert hi==max(best[x] for x in ids)
                assert hi==min(prices[r] for r in subsets if set(r)<=set(s) and (r,tuple(tables[q][h] for h in r)) in cert)
                passed+=1
    print(passed,'priced sufficient transcripts with exact interval endpoints and cheapest observed subcertificates')
    return passed

if __name__=='__main__':test()
