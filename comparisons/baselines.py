"""Exact selection and then completion of the selected citation sets.

The CAS-PG variants adapt Algorithm 1 and Appendix C.2 of Sui and Tang,
arXiv:2610.14996v1, to row loss max_j(t_ij) - B_i. No historical predictor.
Only read(i, j) exposes an outcome. All methods return methods.Result.
"""
from bisect import bisect_left, insort
from random import Random

from methods import Result


def _replace(keys, old, new):
    if old != new:
        keys.pop(bisect_left(keys, old))
        insort(keys, new)


class _Transcript:
    def __init__(self, a, k, read):
        if not 1 <= k <= len(a):
            raise ValueError("k must be between 1 and the number of rows")
        for r in a:
            if (len(r.bounds) != len(r.thresholds)
                    or any(u < 0 for u in r.bounds) or any(h <= 0 for h in r.thresholds)):
                raise ValueError("require paired nonnegative caps and positive thresholds")
        self.a, self.k, self.read = a, k, read
        self.calls = []
        self.seen = [{} for r in a]
        self.live = [set(range(len(r.bounds))) for r in a]
        self.maximum = [0.] * len(a)
        # For ties on a cap, inspect the smaller within-row cell index first.
        self.stack = [sorted(range(len(r.bounds)), key=lambda j: (r.bounds[j], -j))
                      for r in a]
        self.optimistic = [(r.base, -i) for i, r in enumerate(a)]
        self.pessimistic = [(r.base - max(r.bounds, default=0.), -i)
                            for i, r in enumerate(a)]
        self.ordered_opt = sorted(self.optimistic)
        self.ordered_pess = sorted(self.pessimistic)

    def separated(self):
        # The kth pessimistic key beats the (k+1)st optimistic key iff the
        # optimistic top k are all above every possible outsider. Ties use -i.
        return (self.k == len(self.a)
                or self.ordered_pess[-self.k] > self.ordered_opt[-self.k - 1])

    def blockers(self):
        outsider = -self.ordered_opt[-self.k - 1][1]
        weakest = min((-i for _, i in self.ordered_opt[-self.k:]),
                      key=self.pessimistic.__getitem__)
        return weakest, outsider

    def get(self, i, j):
        r = self.a[i]
        self.live[i].remove(j)
        z = self.read(i, j)
        if not 0 <= z <= r.bounds[j]:
            raise ValueError("invalid observation")
        self.calls.append((i, j))
        self.seen[i][j] = z
        while self.stack[i] and self.stack[i][-1] not in self.live[i]:
            self.stack[i].pop()
        u = r.bounds[self.stack[i][-1]] if self.stack[i] else 0.
        v = self.maximum[i] = max(self.maximum[i], z)
        opt = (r.base - v, -i)
        pess = (r.base - max(u, v), -i)
        _replace(self.ordered_opt, self.optimistic[i], opt)
        _replace(self.ordered_pess, self.pessimistic[i], pess)
        self.optimistic[i], self.pessimistic[i] = opt, pess
        return z

    def finish(self):
        if not self.separated():
            raise RuntimeError("selection not certified")
        ids = {-i for _, i in self.ordered_opt[-self.k:]}
        quotes = {}
        for i in sorted(ids):
            r = self.a[i]
            for j, u in enumerate(r.bounds):
                if j in self.live[i] and u >= r.thresholds[j]:
                    self.get(i, j)
            quotes[i] = {j for j, z in self.seen[i].items() if z >= r.thresholds[j]}
        return Result(ids, quotes, self.calls)


def cas_pg(a, k, read):
    """CAS-PG-T style. Shared scenario proxy j is the candidate's pool position."""
    s = _Transcript(a, k, read)
    width = max(len(r.bounds) for r in a)
    residual = [0.] * width
    count = [0] * width
    while not s.separated():
        b, d = s.blockers()
        i = b if s.live[b] else d
        u = a[i].bounds

        def priority(j):
            p = min(u[j], max(0., u[j] / 2 + residual[j] / (count[j] + 1)))
            # For max loss, gain = max(0,p-observed_max), with higher p
            # breaking ties. Ordering by p alone is therefore equivalent.
            return p, -j

        j = max(s.live[i], key=priority)
        z = s.get(i, j)
        residual[j] += z - u[j] / 2
        count[j] += 1
    return s.finish()


def cas_mid(a, k, read):
    """CAS-PG style with row-local IDs. Each unqueried slot has residual zero."""
    s = _Transcript(a, k, read)
    while not s.separated():
        b, d = s.blockers()
        i = b if s.live[b] else d
        s.get(i, s.stack[i][-1])
    return s.finish()


def outsider(a, k, read):
    """Try the optimistic outsider first if its score can still move."""
    s = _Transcript(a, k, read)
    while not s.separated():
        b, d = s.blockers()
        i = d if s.pessimistic[d] < s.optimistic[d] else b
        s.get(i, s.stack[i][-1])
    return s.finish()


def random_order(a, k, read, seed=0):
    """Uniform permutation of all cells, then deterministic citation completion."""
    s = _Transcript(a, k, read)
    pairs = [(i, j) for i, r in enumerate(a) for j in range(len(r.bounds))]
    Random(seed).shuffle(pairs)
    for i, j in pairs:
        if s.separated():
            break
        s.get(i, j)
    return s.finish()


def rowwise(a, k, read):
    """Resolve all maxima exactly, then complete only the winners' citations."""
    s = _Transcript(a, k, read)
    for i, r in enumerate(a):
        while s.stack[i] and r.bounds[s.stack[i][-1]] > s.maximum[i]:
            s.get(i, s.stack[i][-1])
    return s.finish()
