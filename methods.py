"""Reference algorithms for a fixed table of independent score intervals.
Reply ties prefer lower indices. Cap ties prefer larger line positions.
"""
from dataclasses import dataclass

@dataclass
class Request:
    base: float
    bounds: tuple
    thresholds: tuple

@dataclass
class Result:
    ids: set
    quotes: dict
    calls: list

def score(a, i, t):
    return (a[i].base - t, -i)

def brute(a, k, read):
    """Check all lines, then select the k largest keys."""
    rows = []
    calls = []
    for i, r in enumerate(a):
        t = []
        for j, u in enumerate(r.bounds):
            z = read(i, j)
            calls.append((i, j))
            if not 0 <= z <= u:
                raise ValueError('invalid score')
            t.append(z)
        rows.append(t)
    v = sorted(range(len(a)), key=lambda i: score(a, i, max(rows[i], default=0.0)), reverse=True)
    ids = set(v[:k])
    return Result(ids, {i: {j for j, t in enumerate(rows[i]) if t >= a[i].thresholds[j]} for i in ids}, calls)

def lazy(a, k, read):
    """Joint. Check a remaining line on the weakest provisional selection."""
    assert 0 < k <= len(a)
    seen = [{} for _ in a]
    calls = []
    for r in a:
        assert len(r.bounds) == len(r.thresholds) and all((z > 0 for z in r.thresholds))
    queues = [sorted(range(len(r.bounds)), key=lambda j: r.bounds[j]) for r in a]
    observed = [0.0] * len(a)

    def get(i, j):
        assert j not in seen[i]
        z = read(i, j)
        calls.append((i, j))
        if not 0 <= z <= a[i].bounds[j]:
            raise ValueError('invalid score')
        seen[i][j] = z
        observed[i] = max(z, observed[i])

    def best(i):
        return score(a, i, observed[i])

    def worst(i):
        return score(a, i, max(observed[i], a[i].bounds[queues[i][-1]] if queues[i] else 0.0))
    while True:
        v = sorted(range(len(a)), key=best, reverse=True)
        if k == len(a):
            break
        i = min(v[:k], key=worst)
        if worst(i) > best(v[k]):
            break
        get(i, queues[i].pop())
    ids = set(v[:k])
    out = {}
    for i in sorted(ids):
        r = a[i]
        for j, u in enumerate(r.bounds):
            if u >= r.thresholds[j] and j not in seen[i]:
                get(i, j)
        out[i] = {j for j, t in seen[i].items() if t >= r.thresholds[j]}
    return Result(ids, out, calls)

def price(a, k, cost, read):
    """Price. Use residual prices to choose a check on either side."""
    assert 0 < k <= len(a)
    live = [set(range(len(r.bounds))) for r in a]
    assert all((len(r.bounds) == len(r.thresholds) == len(c) and min(c, default=1) > 0 and (min(r.thresholds, default=1) > 0) for r, c in zip(a, cost)))
    slack = [list(x) for x in cost]
    mx = [0.0] * len(a)
    seen = [{} for _ in a]
    calls = []
    dual = 0

    def buy(i, j):
        live[i].remove(j)
        calls.append((i, j))
        z = read(i, j)
        assert 0 <= z <= a[i].bounds[j]
        seen[i][j] = z
        mx[i] = max(mx[i], z)

    def best(i):
        return score(a, i, mx[i])

    def worst(i):
        return score(a, i, max(mx[i], max((a[i].bounds[j] for j in live[i]), default=0)))

    def hit(h):
        nonlocal dual
        i, j = min(h, key=lambda p: slack[p[0]][p[1]])
        delta = slack[i][j]
        dual += delta
        for x, y in h:
            slack[x][y] -= delta
        buy(i, j)
    while True:
        order = sorted(range(len(a)), key=best, reverse=True)
        A = order[:k]
        if k == len(a):
            break
        b = min(A, key=worst)
        d = order[k]
        if worst(b) > best(d):
            break
        z = max(live[b], key=lambda j: (a[b].bounds[j], j))
        h = [(b, z)]
        if worst(d) > worst(b):
            h.extend(((b, j) for j in sorted(live[b]) if j != z))
        else:
            h.extend(((d, j) for j in sorted(live[d])))
        hit(h)
    for i in sorted(A):
        for j in sorted(live[i]):
            if a[i].bounds[j] >= a[i].thresholds[j]:
                hit([(i, j)])
    result = Result(set(A), {i: {j for j, t in seen[i].items() if t >= a[i].thresholds[j]} for i in A}, calls)
    return (result, dual)


def cap_then_repair(a, k, read):
    """Report Cap-only before doing any repairs. Then start Joint with its cache."""
    checked = [{} for _ in a]
    remaining = [[] for _ in a]
    calls = []

    def observe(i, j):
        assert j not in checked[i]
        val = read(i, j)
        assert 0 <= val <= a[i].bounds[j]
        checked[i][j] = val
        calls.append((i, j))

    for i, r in enumerate(a):
        for j, u in enumerate(r.bounds):
            if u >= r.thresholds[j]:
                observe(i, j)
            else:
                remaining[i].append(j)
        remaining[i].sort(key=lambda j: (r.bounds[j], j))

    def outcome(ids):
        return Result(set(ids), {
            i: {j for j, val in checked[i].items() if val >= a[i].thresholds[j]}
            for i in ids
        }, calls.copy())

    first = None
    while True:
        upper = [score(a, i, max(row.values(), default=0))
                 for i, row in enumerate(checked)]
        order = sorted(range(len(a)), key=upper.__getitem__, reverse=True)
        selected = order[:k]
        if first is None:
            first = outcome(selected)
        if k == len(a):
            return first, outcome(selected)
        lower = {i: score(a, i, max(max(checked[i].values(), default=0),
                                   a[i].bounds[remaining[i][-1]] if remaining[i] else 0))
                 for i in selected}
        b = min(selected, key=lower.__getitem__)
        if lower[b] > upper[order[k]]:
            return first, outcome(selected)
        # b's optimistic rank is inside, but its pessimistic rank can be
        # outside. Its largest unchecked cap must still be consequential.
        observe(b, remaining[b].pop())
