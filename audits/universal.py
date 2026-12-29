"""Exact truthful audit logs determined by the output alone.

plan() uses only (base, caps, thresholds, released flags), with no scores.
Ordinals are zero-based, smaller wins ties. Cut limits with second coordinate
-inf / +inf denote approach in the priority coordinate from below / above.
Only the private checklist materialization reads the observed scores.
"""
from dataclasses import dataclass

NEG,POS=float('-inf'),float('inf')
BOTTOM=(NEG,NEG)

@dataclass(frozen=True)
class Public:
    base: object
    cap: tuple
    th: tuple

    def key(self,i,v):
        return self.base-v,-i

def strip(rows):
    return [Public(r.base,r.cap,r.th) for r in rows]

def plan(rows,release):
    """Input policy and a feasible set of selected IDs with their flags.

    For selected candidates return exactly the forced positions.
    For rejected candidates return the pivotal positions; one private check
    per category containing such positions is necessary and sufficient.
    """
    if not release or not set(release)<=set(range(len(rows))):
        raise ValueError('Invalid selection.')
    best=[]
    lower=[]
    floor=BOTTOM
    for i,r in enumerate(rows):
        assert len(r.cap)==len(r.th)
        assert all(u>=0 and t>0 for u,t in zip(r.cap,r.th))
        if i not in release:
            floor=max(floor,r.key(i,max(r.cap,default=0)))
            continue
        flags=set(release[i])
        if any(not 0<=j<len(r.cap) or r.cap[j]<r.th[j] for j in flags):
            raise ValueError('Infeasible flags.')
        a=max((r.th[j] for j in flags),default=0)
        best.append(r.key(i,a))
        # Largest possible penalty and whether this endpoint is attained.
        b,closed=max(((u,True) if j in flags or u<t else (t,False)
                     for j,(u,t) in enumerate(zip(r.cap,r.th))),default=(0,True))
        lower.append((r.base-b,-i if closed else POS, -i))
    ceiling=min(best)
    if not floor<ceiling:
        raise ValueError('Infeasible ranking.')
    # Lowest feasible selected key, as a cut including all possible ties.
    # At a nonattained lower endpoint use +inf in the tie field.
    def clipped_lower(z,tie,ident):
        if (z,tie)>floor:
            return z,tie
        return floor[0], (ident if ident>floor[1] else POS)
    A=min(clipped_lower(*lo) for lo in lower)
    # Highest feasible rejected key. Symmetric use of -inf at an open endpoint.
    def clipped_upper(i,r):
        if r.key(i,0)<ceiling:
            return r.key(i,0)
        return ceiling[0], (-i if -i<ceiling[1] else NEG)
    T=max((clipped_upper(i,r) for i,r in enumerate(rows)
           if i not in release),default=BOTTOM)
    forced=[]
    for i,r in enumerate(rows):
        if i in release:
            ids=tuple(j for j,(u,t) in enumerate(zip(r.cap,r.th))
                      if u>=t or r.key(i,u)<T)
        elif A<r.key(i,0):
            ids=tuple(j for j,u in enumerate(r.cap) if u>0 and r.key(i,u)<ceiling)
        else:
            ids=()
        assert all(r.cap[j]>0 for j in ids)
        forced.append(ids)
    return forced

def checklist(positions,release,scores,labels):
    """The owner offers one maximum over pivotal positions per rejected group."""
    checks=[]
    for i,items in enumerate(positions):
        if i in release:
            checks.append(items)
            continue
        winner={}
        for j in items:
            g=labels[i][j]
            if g not in winner or scores[i][winner[g]]<scores[i][j]:
                winner[g]=j
        checks.append(tuple(winner.values()))
    return checks
