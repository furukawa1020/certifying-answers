"""Minimum cost bounds, cheapest additional audit and three online audits."""
from collections import defaultdict
from api import score, certifies, certificates

def interval(a,k,c,seen,W):
    """Requires only the observation map seen={(i,j):value} and selected W.
    Returns lower and upper costs and a cheapest subcertificate (set of observed pairs).
    """
    assert 1<=k<=len(a) and len(W)==k
    assert all(0<=i<len(a) and 0<=j<len(a[i].bounds) and 0<=x<=a[i].bounds[j] for (i,j),x in seen.items())
    def endpoint(easy):
        return [[seen.get((i,j),0 if (i in W)==easy else u) for j,u in enumerate(r.bounds)] for i,r in enumerate(a)]
    soft=endpoint(True);hard=endpoint(False)
    selected=set(sorted(range(len(a)),key=lambda i:(max(hard[i],default=0)-a[i].base,i))[:k])
    assert W==selected and certifies(a,k,hard,set(seen))
    def cost(z):return sum(c[i][j] for i,j in z)
    L=certificates(a,k,soft,c)['joint'];U=certificates(a,k,hard,c)['joint']
    assert U<=seen.keys() and certifies(a,k,hard,U)
    assert cost(L)<=cost(U)<=cost(seen)
    return cost(L),cost(U),U

def cheapest(a,k,t,S,W):
    S=set(S);W=set(W)
    n=len(a);L=set(range(n))-W
    assert len(W)==k and certifies(a,k,t,S)
    if not L:return set()
    H=lambda i,x: score(a,i,x)
    U=[{(i,j) for j in range(len(r.bounds)) if (i,j) not in S} for i,r in enumerate(a)]
    h={(i,j):H(i,u) for i,r in enumerate(a) for j,u in enumerate(r.bounds)}
    v={(i,j):H(i,t[i][j]) for i,j in h}
    y=[H(i,0) for i in range(n)]
    P=y.copy()
    for i,j in S:P[i]=min(P[i],v[i,j])
    D=[min(P[i],min((h[e] for e in U[i]),default=P[i])) for i in range(n)]
    R=[H(i,max(t[i],default=0)) for i in range(n)]
    assert W==set(sorted(range(n),key=R.__getitem__,reverse=True)[:k])
    c,s,x=[max(z[i] for i in L) for z in [D,R,P]]
    b,r,d=[min(z[i] for i in W) for z in [D,R,P]]
    assert c<=s<=x<b<=r<=d
    # f is constant on each half-open band. Include cap and actual keys to
    # keep every witness test constant on each band as well.
    delta=defaultdict(int)
    start=len(L)
    for i in L:delta[y[i]]-=1
    for i in W:
        for j,u in enumerate(a[i].bounds):
            if u>=a[i].thresholds[j]: start+=1
            else: delta[h[i,j]]+=1
    keys=sorted(set(y)|set(h.values())|set(v.values()))
    f={};cost=start
    for p in keys:
        cost+=delta[p];f[p]=cost
    C=min(f[p] for p in keys if s<=p<r)
    possibles=[p for p in keys if s<=p<r and f[p]==C]
    lower_left=[keys[j+1] for j,p in enumerate(keys) if c<=p<x and f[p]<C]
    lower_right=[p for p in keys if b<=p<d and f[p]<C]
    e=max(lower_left,default=None)
    q=min(lower_right,default=None)
    assert e is None or e<=s
    assert q is None or q>=r
    def need(p):
        A={u for i in W for u in U[i] if h[u]<=p}
        B={i for i in L if P[i]>p}
        blockers=set()
        if e is not None:
            options=[]
            for i in L:
                if R[i]>=e:
                    J={u for u in U[i] if h[u]<e}
                    shared=i in B and any(v[u]<=p for u in J)
                    options.append((len(J)-int(shared),i,J))
            blockers=min(options)[2]
        if q is not None and not any(v[u]<=q for u in A):
            blockers.add(min(u for i in W for u in U[i] if v[u]<=q))
        out=A|blockers
        for i in B:
            if not any(u in out and v[u]<=p for u in U[i]):
                out.add(min(u for u in U[i] if v[u]<=p))
        return out
    known=[p for p in possibles if x<=p<b]
    if known:return need(known[0])
    cuts=[]
    left=[p for p in possibles if p<x]
    right=[p for p in possibles if p>=b]
    if left:cuts.append(left[-1])
    if right:cuts.append(right[0])
    return min(map(need,cuts),key=len)

def nearest(a,k,S,W,query):
    K=set(range(len(a)))-set(W)
    assert len(W)==k
    if not K:return []
    n=len(a);seen=dict(S)
    start=len(K);change=defaultdict(int)
    H=lambda i,x:score(a,i,x)
    h={(i,j):H(i,u) for i,r in enumerate(a) for j,u in enumerate(r.bounds)}
    y=[H(i,0) for i in range(n)]
    for i in K:change[y[i]]-=1
    for i in W:
        for j,u in enumerate(a[i].bounds):
            if u>=a[i].thresholds[j]:
                assert (i,j) in S
                start+=1
            else:change[h[i,j]]+=1
    path=[]
    while True:
        P=y[:];D=y[:]
        U=[[] for _ in a]
        for ij in h:
            i,j=ij
            if ij in seen:P[i]=min(P[i],H(i,seen[ij]))
            else:U[i].append(ij);D[i]=min(D[i],h[ij])
        D=[min(r,v)for r,v in zip(D,P)]
        c,x=[max(z[i] for i in K) for z in [D,P]]
        b,d=[min(z[i] for i in W) for z in [D,P]]
        assert c<=x<b<=d
        events=sorted(set(change)|{c,x,b,d})
        val=start;f={}
        for u in events:
            val+=change.get(u,0);f[u]=val
        upper=min(f[u] for u in events if x<=u<b)
        left=[events[j+1] for j,u in enumerate(events) if c<=u<x and f[u]<upper]
        right=[u for u in events if b<=u<d and f[u]<upper]
        if left:
            edge=left[-1]
            choices=[]
            for i in K:
                if P[i]>=edge:
                    pool=[ij for ij in U[i] if h[ij]<edge]
                    assert pool
                    choices.append((len(pool),i,min(pool,key=lambda ij:(h[ij],ij))))
            ij=min(choices)[2]
        elif right:
            edge=right[0]
            ij=min((ij for i in W for ij in U[i] if h[ij]<=edge),key=lambda ij:(h[ij],ij))
        else:
            break
        assert ij not in seen
        seen[ij]=query(*ij);path.append(ij)
    return path

def finish(a,k,c,seen,W,read):
    """Tighten until the minimum certificate cost itself is certified.
    Return all observations (copy), an optimal observed proof, the path of
    endpoint bounds, and audit cells in order. Prices must be positive.
    """
    assert 1<=k<=len(a) and len(W)==k
    assert all(0<=i<len(a) and 0<=j<len(a[i].bounds) and 0<=x<=a[i].bounds[j] for (i,j),x in seen.items())
    obs=dict(seen);bounds=[];trace=[]
    def endpoint(easy):
        return [[obs.get((i,j),0 if (i in W)==easy else u) for j,u in enumerate(r.bounds)] for i,r in enumerate(a)]
    def cost(z):
        return sum(c[i][j] for i,j in z)
    while True:
        soft=endpoint(True);hard=endpoint(False)
        if not bounds:
            selected=set(sorted(range(len(a)),key=lambda i:(max(hard[i],default=0)-a[i].base,i))[:k])
            assert W==selected and certifies(a,k,hard,set(obs))
        A=certificates(a,k,soft,c)['joint']
        B=certificates(a,k,hard,c)['joint']
        lo,hi=cost(A),cost(B)
        assert B<=obs.keys() and lo<=hi<=cost(obs)
        if bounds:
            assert bounds[-1][0]<=lo<=hi<=bounds[-1][1]
        bounds.append((lo,hi))
        if lo==hi:
            assert certifies(a,k,hard,B)
            return obs,B,bounds,trace
        missing=A-obs.keys()
        assert missing
        i,j=min(missing,key=lambda p:(c[p[0]][p[1]],p[0],p[1]))
        value=read(i,j)
        assert 0<=value<=a[i].bounds[j]
        obs[i,j]=value;trace.append((i,j))

def largest(a,k,c,seen,W,read):
    """Tighten until the minimum certificate cost itself is certified.
    Return all observations (copy), an optimal observed proof, the path of
    endpoint bounds, and audit cells in order. Prices must be positive.
    """
    assert 1<=k<=len(a) and len(W)==k
    assert all(0<=i<len(a) and 0<=j<len(a[i].bounds) and 0<=x<=a[i].bounds[j] for (i,j),x in seen.items())
    obs=dict(seen);bounds=[];trace=[]
    def endpoint(easy):
        return [[obs.get((i,j),0 if (i in W)==easy else u) for j,u in enumerate(r.bounds)] for i,r in enumerate(a)]
    def cost(z):
        return sum(c[i][j] for i,j in z)
    while True:
        soft=endpoint(True);hard=endpoint(False)
        if not bounds:
            selected=set(sorted(range(len(a)),key=lambda i:(max(hard[i],default=0)-a[i].base,i))[:k])
            assert W==selected and certifies(a,k,hard,set(obs))
        A=certificates(a,k,soft,c)['joint']
        B=certificates(a,k,hard,c)['joint']
        lo,hi=cost(A),cost(B)
        assert B<=obs.keys() and lo<=hi<=cost(obs)
        if bounds:
            assert bounds[-1][0]<=lo<=hi<=bounds[-1][1]
        bounds.append((lo,hi))
        if lo==hi:
            assert certifies(a,k,hard,B)
            return obs,B,bounds,trace
        missing=A-obs.keys()
        assert missing
        i,j=min(missing,key=lambda p:(-a[p[0]].bounds[p[1]],p[0],p[1]))
        value=read(i,j)
        assert 0<=value<=a[i].bounds[j]
        obs[i,j]=value;trace.append((i,j))
