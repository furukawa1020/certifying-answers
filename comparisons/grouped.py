"""Group-price scan and offline comparator for a complete reply per request."""


def key(a, i, values):
    return a[i].base - max(values, default=0), -i


def needs_line(row):
    return any(u >= th for u, th in zip(row.bounds, row.thresholds))


def grouped_scan(a, k, read):
    """Run an online selector whose only access to scores is read(question)."""
    rows = {}
    best = [key(a, i, ()) for i in range(len(a))]
    worst = [key(a, i, r.bounds) for i, r in enumerate(a)]
    while True:
        order = sorted(range(len(a)), key=best.__getitem__, reverse=True)
        win = set(order[:k])
        b = min(win, key=worst.__getitem__)
        if k == len(a) or worst[b] > best[order[k]]:
            break
        assert b not in rows
        rows[b] = tuple(read(b))
        best[b] = worst[b] = key(a, b, rows[b])
    for i in sorted(win - rows.keys()):
        if needs_line(a[i]):
            rows[i] = tuple(read(i))
    quotes = {i: {j for j, z in enumerate(rows.get(i, ())) if z >= a[i].thresholds[j]}
              for i in win}
    return win, quotes, set(rows)


def minimum_rows(a, k, t):
    """Compute minimum group size, breaking ties by expanded cells and index.

    An unqueried winner is safe at cut p iff its worst key beats p AND no
    possible line reaches its citation threshold. An unqueried loser is safe
    iff its best key is <= p. Each other row must be queried once, and that
    suffices since a whole-row response is exact. The largest optimistic
    loser of any sufficient transcript defines a feasible cut, so minimizing
    over cuts is exact. Winner requirements only increase as p rises; only
    a loser's optimistic key can improve cost after the left endpoint.
    """
    all_rows = range(len(a))
    real = [key(a, i, t[i]) for i in all_rows]
    order = sorted(all_rows, key=real.__getitem__, reverse=True)
    win, lose = order[:k], order[k:]
    floor = real[lose[0]] if lose else (-float('inf'), 0)
    ceiling = real[win[-1]]
    low = {i: key(a, i, a[i].bounds) for i in win}
    high = {i: key(a, i, ()) for i in lose}
    cite = {i for i in win if needs_line(a[i])}
    def required(p):
        return cite | {i for i in win if low[i] <= p} | {i for i in lose if high[i] > p}
    cuts = {floor} | {v for v in high.values() if floor <= v < ceiling}
    return min((required(p) for p in cuts),
               key=lambda ids: (len(ids), sum(len(a[i].bounds) for i in ids), sorted(ids)))


def expand(a, rows):
    return {(i, j) for i in rows for j in range(len(a[i].bounds))}
