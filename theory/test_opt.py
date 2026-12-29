"""Compare weighted certificate costs to exhaustive endpoint search."""
from fractions import Fraction
from itertools import product
from random import Random
from api import Request, certificates, certifies, weighted_min
from fixtures import fixtures


def enumerate_certs(a, k, t):
    cells = [(i, j) for i, v in enumerate(t) for j, _ in enumerate(v)]
    def winners(v):
        return frozenset(sorted(range(len(a)), key=lambda i: max(v[i], default=0)-a[i].base)[:k])
    truth = winners(t)
    def cites(v):
        return {(i, j) for i, j in cells if i in truth and v[i][j] >= a[i].thresholds[j]}
    target = cites(t)
    # Both endpoints and the actual value permit checking every possible
    # observation set with a single enumeration over possible worlds.
    alphabet = [{0, t[i][j], a[i].bounds[j]} for i, j in cells]
    changed_sel = set()
    changed_cit = set()
    x = list(map(list, t))
    worlds = 0
    for world in product(*alphabet):
        worlds += 1
        mask = 0
        for pos, ((i, j), z) in enumerate(zip(cells, world)):
            x[i][j] = z
            if t[i][j] != z:
                mask |= 1 << pos
        if winners(x) != truth:
            changed_sel.add(mask)
        if cites(x) != target:
            changed_cit.add(mask)
    obs = range(1 << len(cells))
    good_sel = {b for b in obs if all(b & w for w in changed_sel)}
    good_cit = {b for b in obs if all(b & w for w in changed_cit)}
    return cells, good_sel, good_cit, worlds


def verify(a, k, t, c, ref):
    cells, good_sel, good_cit, _ = ref
    costs = [sum(c[i][j] for pos, (i, j) in enumerate(cells) if mask & (1<<pos))
             for mask in range(1 << len(cells))]
    def mask(coords):
        return sum(1 << cells.index(cell) for cell in coords)
    min_sel = min(costs[b] for b in good_sel)
    min_joint = min(costs[b] for b in good_sel & good_cit)
    min_cit = min(costs[b] for b in good_cit)
    cheapest_cit = {b for b in good_cit if costs[b] == min_cit}
    assert len(cheapest_cit) == 1
    cit = next(iter(cheapest_cit))
    options = [costs[b | cit] for b in good_sel if costs[b] == min_sel]
    assert min_joint <= min(options) <= max(options) <= 2*min_joint
    assert weighted_min(a, k, t, c)[0] == min_joint
    for worst in (False, True):
        sets = certificates(a, k, t, c, worst_tie=worst)
        ret = {key:mask(value) for key, value in sets.items()}
        assert ret['sel'] in good_sel and costs[ret['sel']] == min_sel
        assert ret['cite'] == cit
        assert ret['joint'] in good_sel & good_cit and costs[ret['joint']] == min_joint
        assert ret['seq'] == ret['sel'] | cit and costs[ret['seq']] == (max if worst else min)(options)
        assert certifies(a, k, t, sets['sel'], joint=False)
        assert certifies(a, k, t, sets['seq']) and certifies(a, k, t, sets['joint'])
    return min_joint, min(options), max(options)


def tightness():
    a = [Request(1.,(.5,),(.5,)),Request(.8,(.5,),(1.,))]
    t = [(0.,),(.5,)]
    ref = enumerate_certs(a, 1, t)
    for eps in [Fraction(1, 2), Fraction(1, 64), Fraction(1, 10**9), Fraction(1, 10**18)]:
        assert verify(a, 1, t, [[1], [1-eps]], ref) == (1, 2-eps, 2-eps)
    assert verify(a, 1, t, [[1], [1]], ref) == (1, 1, 2)
    for m in [2, 3, 10, 100, 1000]:
        a = [Request(1.,(.5,)*m,(.5,)*m)] + [Request(.8,(.5,),(1.,))]*(m-1)
        t = [(0.,)*m]+[(.5,)]*(m-1)
        c = [[1]*m]+[[1]]*(m-1)
        for adverse in [False, True]:
            certs = certificates(a, 1, t, c, worst_tie=adverse)
            assert {key:len(v) for key, v in certs.items()} == dict(sel=m-1, cite=m, joint=m, seq=2*m-1)
            assert certifies(a, 1, t, certs['sel'], joint=False)
            assert certifies(a, 1, t, certs['joint'])


def main():
    tightness()
    rng = Random(879944)
    instances = worlds = subsets = assignments = 0
    for _, a, k, t in fixtures():
        ref = enumerate_certs(a, k, t)
        instances += 1
        worlds += ref[-1]
        subsets += 1 << len(ref[0])
        for c in [[[1]*len(x) for x in t], [[rng.randint(1,11) for _ in x] for x in t]]:
            verify(a, k, t, c, ref)
            assignments += 1
    print('instances', instances, 'worlds', worlds, 'subsets', subsets, 'price assignments', assignments)
    return instances, worlds, subsets, assignments


if __name__ == '__main__':
    main()
