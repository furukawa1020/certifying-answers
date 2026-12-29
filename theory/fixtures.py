"""The grid, seeded multi-line cases and gap example used in Section 7.1."""
from itertools import product
from random import Random
from api import Request

def fixtures():
    R=Request
    # Enumerate every pair and triple of rows in this alphabet, all realized
    # integer values, both threshold settings and all admissible k.
    alphabet=[(R(b,(),()),()) for b in (0,1)]
    for b,u,t in product((0,1),(0,2),(1,2)):
        for x in range(u+1):
            alphabet.append((R(b,(u,),(t,)),(x,)))
    for m in (2,3):
        for case in product(alphabet,repeat=m):
            a,x=zip(*case)
            for k in range(1,m+1):yield 'grid',a,k,x
    rng=Random(20261229)
    # Additional multi-coordinate fixtures, including empty rows, base ties,
    # zero caps and cuts strictly below, equal to or above a cap.
    for _ in range(600):
        m=rng.randrange(1,6)
        counts=[0]*m
        for q in range(rng.randrange(2,8)):
            counts[rng.randrange(m)]+=1
        a=[];x=[]
        for c in counts:
            u=tuple(rng.randrange(5)/4 for _ in range(c))
            t=tuple(rng.randrange(1,6)/4 for _ in range(c))
            a.append(R(rng.randrange(-2,6)/4,u,t))
            x.append(tuple(rng.choice((0,b/2,b)) for b in u))
        for k in range(1,m+1):yield 'multi',a,k,x
    # A loose optimistic outsider makes lazy inspection suboptimal.
    yield 'gap',[R(1.,(.5,)*5,(1.,)*5),R(.6,(.5,),(.6,))],1,[(0.,)*5,(.5,)]
