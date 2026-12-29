"""Connect the finite checks to the public implementation in the repository root."""
import collections
from math import inf
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from methods import Request, Result, score, lazy, brute
from optimal import certificates, certifies

# Alternative weighted cost sweep used by the original cross-check.
def weighted_min(a,k,t,c):
 n=len(a)
 assert len(t)==len(c)==n and 1<=k<=n
 for r,v,cost in zip(a,t,c):
  assert len(r.bounds)==len(r.thresholds)==len(v)==len(cost)
  assert all(0<=x<=u and y>0 and z>0 for x,u,y,z in zip(v,r.bounds,r.thresholds,cost))
 real=[score(a,i,max(t[i],default=0.)) for i in range(n)]
 ids=sorted(range(n),key=real.__getitem__,reverse=True)
 win=ids[:k];lose=ids[k:];start=max((real[i] for i in lose),default=(-inf,0));end=min(real[i] for i in win)
 # Events are the cost increments when a cut is reached. A true loser can pay
 # the cheapest known witness below the cut, or zero if its base already loses.
 events=collections.Counter();cost=0
 for i in win:
  for j,u in enumerate(a[i].bounds):
   if u>=a[i].thresholds[j]:cost+=c[i][j]
   else:events[score(a,i,u)]+=c[i][j]
 for i in lose:
  offers=[(score(a,i,x),p) for x,p in zip(t[i],c[i])]+[(score(a,i,0.),0)]
  first=min(offers)[1];cost+=first;prev=first
  for key,val in sorted(offers):
   events[key]+=min(prev,val)-prev;prev=min(prev,val)
 for v in list(events):
  if v<=start:cost+=events.pop(v)
 best=(cost,start)
 for v in sorted(events):
  if v>=end:break
  cost+=events[v];best=min(best,(cost,v))
 return best

# Parallel membership checks and citation fills (Theorem 9).
def parallel(a,k,read,p,kind='both'):
 assert kind in ('both','membership','greedy','greedy_fill') and p>=1
 n=len(a);obs=[{}for i in a];scores=[0]*n
 queues=[sorted(range(len(row.bounds)),key=row.bounds.__getitem__) for row in a]
 batches=[];reported=set();jobs=[]
 def key(i):return score(a,i,scores[i])
 def worst(i):return score(a,i,max(scores[i],a[i].bounds[queues[i][-1]] if queues[i] else 0))
 while True:
  v=sorted(range(n),key=key,reverse=True);A=set(v[:k])
  out=key(v[k]) if k<n else (-float('inf'),0)
  ready={i for i in A if worst(i)>out}
  assert reported<=ready
  for i in sorted(ready-reported):
   for j,u in enumerate(a[i].bounds):
    if u>=a[i].thresholds[j] and j not in obs[i]:jobs.append((i,j))
  reported=ready
  b=sorted(A-ready,key=worst)
  if not b and not jobs: break
  if b and kind in ('both','membership'):
   G=set(sorted(range(n),key=worst,reverse=True)[:k])
   b=[i for i in b if i not in G] or [b[0]]
  row_tasks=[(i,queues[i].pop()) for i in b[:p]]
  size=0 if b and kind in ('membership','greedy') else min(len(jobs),p-len(row_tasks))
  batch=row_tasks+jobs[:size]
  jobs=jobs[size:]
  assert batch
  batches.append(batch)
  for i,j in batch:
   assert j not in obs[i]
   x=read(i,j);obs[i][j]=x;scores[i]=max(scores[i],x)
   assert 0<=x<=a[i].bounds[j]
 # Observations used to discharge citations in definite winners must never
 # cause re-entry to the candidate queue. Leaving their cap in the queue is safe.
 return Result(A,{i:{j for j,z in obs[i].items() if z>=a[i].thresholds[j]} for i in A},[e for batch in batches for e in batch]),batches
