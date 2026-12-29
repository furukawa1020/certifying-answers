"""Check the tight unit-price guarantee for Joint by truth-table enumeration.

Run python -B sharp10.py from this directory. Only Joint itself is imported.
For fixed observations, endpoint completions suffice: if membership can
change, placing the competing replies at opposite endpoints reveals it.
An unfixed citation on a fixed reply also differs between endpoints.
The independent oracle enumerates all subsets and these completions. This
is a finite consistency check, not a substitute for the general proof.
"""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product

from api import Request, lazy


@lru_cache(None)
def compatibility(size):
    """Each mask denotes a subset of the specified lines. Worlds are bitsets."""
    outcomes = range(1 << size)
    fixed = [sum(1 << x for x in outcomes if x & (1 << j)) for j in range(size)]
    result = []
    for x in outcomes:
        masks = [(1 << (1 << size)) - 1]
        for j, yes in enumerate(fixed):
            keep = yes if x & (1 << j) else ~yes
            masks.extend([a & keep for a in masks])
        result.append(tuple(masks))
    return tuple(result)


def evaluate(replies, k, totals):
    locations = [(i, j) for i, r in enumerate(replies)
                 for j in range(len(r.bounds))]
    pos = {v: 1 << h for h, v in enumerate(locations)}
    size = len(locations)
    possible = compatibility(size)
    outputs = defaultdict(int)
    instances = []
    candidates = range(len(replies))
    per_reply = [sum(pos[i, j] for j in range(len(r.bounds)))
                 for i, r in enumerate(replies)]
    width = max(map(int.bit_count, per_reply))
    for world in range(1 << size):
        scores = [tuple(u if pos[i, j] & world else 0
                        for j, u in enumerate(r.bounds))
                  for i, r in enumerate(replies)]
        keys = [(r.base - max(t, default=0), -i)
                for i, (r, t) in enumerate(zip(replies, scores))]
        chosen = frozenset(sorted(candidates, key=keys.__getitem__,
                                  reverse=True)[:k])
        cited = frozenset((i, j) for i in chosen
                          for j, t in enumerate(scores[i])
                          if t >= replies[i].thresholds[j])
        decision = chosen, cited
        outputs[decision] |= 1 << world
        instances.append((scores, keys, decision))
    for world, (scores, keys, decision) in enumerate(instances):
        chosen, cited = decision
        result = lazy(replies, k, lambda i, j: scores[i][j])
        assert result.ids == chosen and set(result.quotes) == chosen
        assert {(i, j) for i, lines in result.quotes.items() for j in lines} == cited
        cost = len(result.calls)
        assert cost == len(set(result.calls))
        checked = sum(pos[p] for p in result.calls)
        touched = {i for i, _ in result.calls} - chosen
        z = len(touched)
        weakest = min(keys[i] for i in chosen)
        assert all((replies[i].base, -i) > weakest for i in touched)
        different = ~outputs[decision]
        assert not possible[world][checked] & different
        # Enumerate all certificates, even those more expensive than Joint.
        best = size + 1
        # Bound the cost of Joint-only lines by their count times the
        # maximum price and that of a certificate from below by its size
        # times the minimum price. This checks the coefficient of the ratio.
        slope = (k + 1) * width - 1
        for subset, compatible in enumerate(possible[world]):
            if compatible & different:
                continue
            assert all(subset & per_reply[i] for i in touched)
            assert (checked & ~subset).bit_count() <= slope * subset.bit_count()
            best = min(best, subset.bit_count())
        assert z <= best <= cost <= (k + z) * width
        assert cost <= (k + 1) * width * best
        totals['cases'] += 1
        totals['subsets'] += 1 << size
        totals['empty'] += best == 0
        totals['tight'] += bool(best and cost == (k + 1) * width * best)
        totals['multiple_rejected'] += z > 1
        if best and cost == (k + 1) * width * best:
            totals[k, width] += 1


def enumerate_boxes():
    totals = Counter()
    for n, m in [(2, 1), (2, 2), (2, 3), (3, 1), (3, 2), (4, 1)]:
        for bases in product((3, 4), repeat=n):
            for thresholds in product((2, 3), repeat=n*m):
                a = [Request(b, (2,)*m, thresholds[i*m:i*m+m])
                     for i, b in enumerate(bases)]
                for k in range(1, n):
                    evaluate(a, k, totals)
    # Unequal caps, an empty reply, ties in priority, and subthreshold lines.
    menu = [Request(2, (), ()), Request(2, (1,), (1,)),
            Request(1, (1,), (2,)), Request(3, (1, 2), (2, 1)),
            Request(3, (2, 1), (3, 2)), Request(4, (3, 2), (4, 3))]
    for a in product(menu, repeat=3):
        for k in (1, 2):
            evaluate(a, k, totals)
    for k, m in [(1, 1), (1, 2), (1, 3), (2, 1), (2, 2), (3, 1)]:
        assert totals[k, m] > 0
    return totals


def construction(k, m):
    """Scale scores by ten. The last line scheduled per reply has index 0."""
    a = [Request(b, (5,)*m, (10,)*m) for b in [10]*k + [8]]
    def read(i, j):
        return 5 if i in (0, k) and j == 0 else 0
    result = lazy(a, k, read)
    order = list(reversed(range(k))) + [k]
    assert result.calls == [(i, j) for i in order for j in reversed(range(m))]
    assert result.ids == set(range(k)) and not any(result.quotes.values())
    # One rival check suffices, because even worst-case retained priorities
    # are strictly above the rival. No check at all permits the reverse.
    assert min(r.base - max(r.bounds) for r in a[:-1]) > a[k].base - read(k, 0)
    assert a[0].base - max(a[0].bounds) < a[k].base
    for spread in (1, 2, 10000):
        paid = sum(1 if p == (k, 0) else spread for p in result.calls)
        assert paid == 1 + ((k + 1) * m - 1) * spread
    return len(result.calls)


if __name__ == '__main__':
    assert __debug__, 'Run with assertions enabled.'
    tally = enumerate_boxes()
    print(dict(tally))
    for k in (1, 2, 3, 20, 108):
        for width in (1, 2, 3, 17):
            assert construction(k, width) == (k + 1) * width
    print('20 tight constructions verified, including k=20, m=3: 63 vs 1.')
