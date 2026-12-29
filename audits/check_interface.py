"""Replay the three public levels and test omissions on the mixed policy."""
from collections import Counter
from decimal import Decimal, localcontext
from replay_tables import batches
from tool.audit import Audit

def string(v):
    with localcontext() as ctx:
        ctx.prec = 1100
        decimal = Decimal(v.numerator)/Decimal(v.denominator)
        assert decimal == v
        return str(decimal)

def data(rows, scores, groups, k):
    # Simulate the original decision, keeping only the unordered set and its flags.
    top = set(sorted(range(len(rows)), key=lambda i: rows[i].key(i,max(scores[i])),reverse=True)[:k])
    selected, candidates, bank = {}, [], {}
    for i,r in enumerate(rows):
        if i in top:
            selected[str(i)] = [str(j) for j,x in enumerate(scores[i]) if x >= r.th[j]]
        items = [dict(id=str(j),source=str(groups[i][j]),cap=string(u),threshold=string(r.th[j]))
                 for j,u in enumerate(r.cap)]
        candidates.append(dict(id=str(i),base=string(r.base),items=items))
        bank[str(i)] = {str(j):string(x) for j,x in enumerate(scores[i])}
    return dict(k=k,candidates=candidates,selected=selected),bank

def invalid(verifier, entries):
    try:
        verifier.verify(verifier.log,entries)
    except ValueError:
        return
    raise AssertionError('Expected rejection')

def main():
    totals = Counter()
    for task,_,sets in batches():
        k = dict(dev_lm=108,dev_ce=108,train_7b=223,scifact=240)[task]
        for rows,scores,groups in sets:
            policy,bank = data(rows,scores,groups,k)
            for level in ('candidate','source','item','mixed'):
                auditor = Audit(policy,level)
                offer = Audit(policy,level).offer(bank)
                assert auditor.verify(auditor.log,offer)
                totals[level] += len(offer)
            # Only mixed is used for these negative tests.
            for j in range(len(offer)):
                offer[j],offer[-1] = offer[-1],offer[j]
                entry = offer.pop()
                invalid(auditor,offer)
                offer.append(entry)
                offer[j],offer[-1] = offer[-1],offer[j]
                totals['omitted'] += 1
            for j,x in enumerate(offer):
                i,u = int(x['candidate']),int(x['item'])
                if i in auditor.release and rows[i].cap[u] >= rows[i].th[u]:
                    bad = offer.copy()
                    bad[j] = dict(x,score='0' if u in auditor.release[i] else string(rows[i].th[u]))
                    invalid(auditor,bad)
                    totals['flipped'] += 1
                    break
            invalid(auditor,[x if x['candidate'] in policy['selected'] else dict(x,score='0') for x in offer])
            totals['zeroed'] += 1
    assert totals == Counter(candidate=10411,source=10669,item=11511,mixed=10669,
                             omitted=10669,flipped=7,zeroed=7)
    print(dict(totals))

if __name__=='__main__':
    main()
