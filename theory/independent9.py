"""Independent finite-world checks for certificates, audit cost and parallelism.

Run python -B theory/independent9.py from the repository root.
Only the code under test imports the paper's algorithms. The reference below
uses truth tables and bit sets over worlds, never a separating cut, endpoint
pair, online trace or sweep algorithm. Each finite domain includes both
endpoints, with interior values on some axes. This is a finite regression
test, not a proof or extra benchmark questions.
"""
from itertools import product
from collections import Counter
from random import Random
import json


def public_cases():
    """Prescribe tight examples, both orientations of cheap audits, and ties."""
    rng = Random(45613)
    # An unread winner can change the optimal cost even after the decision
    # is certain. Include many small separations and repeated cap values.
    for n in range(3, 8):
        for k in range(1, n):
            for flavor in range(3):
                widths = [1] * n
                for j in range(7 - n):
                    widths[rng.randrange(n)] += 1
                rows = []
                for i, w in enumerate(widths):
                    b = 4 if i < k else 3
                    caps = (2,) * w
                    thresholds = (3,) * w
                    if flavor == 1:
                        caps = tuple(rng.choice((2, 3)) for _ in range(w))
                        thresholds = tuple(4 if rng.randrange(4) else u for u in caps)
                    if flavor == 2:
                        b = 4
                    rows.append((b, caps, thresholds))
                if flavor == 1:
                    rng.shuffle(rows)
                yield rows, k, ()
    # A log can leave cheaper solutions possible on BOTH sides.
    # Winner (10) has two known zeros and one hidden value in {0,4}.
    # Both losers (8) have an observed 3 and other cells with cap 6.
    # Hidden 4 in the winner and zeros in both losers require checking
    # one winner cell AND all remaining cells of one rejected row.
    for left in (1, 2):
        for wpos in range(3):
            for mirrored in (False, True):
                rivals = [(8, (3,) + (6,) * left, (12,) * (1 + left))] * 2
                rivals.insert(wpos, (10, (7, 7, 4), (12,) * 3))
                if mirrored:
                    rivals = [(b, u[::-1], th) for b,u,th in rivals]
                yield rivals, 1, ('both',)
    # Corollary 4 equality family. Use integer scaling, including k=N.
    for n in range(1, 6):
        for k in range(1, n + 1):
            for m in range(1, 4):
                h = min(k * m, n - k + 1)
                rows = []
                for i in range(k):
                    w = min(m, max(h - i * m, 0))
                    rows.append((10, (5,) * w, (5,) * w))
                rows += [(8, (5,), (10,))] * (h - 1)
                rows += [(0, (), ())] * (n - len(rows))
                yield rows, k, ('tight', m)
    # Empty rows, zero caps, tied keys, varying thresholds and interior values.
    for _ in range(50):
        n = rng.randrange(2, 6)
        widths = [0] * n
        for j in range(5):
            widths[rng.randrange(n)] += 1
        rows = []
        for w in widths:
            caps = tuple(rng.randrange(4) for _ in range(w))
            cuts = tuple(rng.randrange(1, 5) for _ in range(w))
            rows.append((rng.randrange(5), caps, cuts))
        yield rows, rng.randrange(1, n + 1), ('interior',)


def ref(rows, k, tag):
    """Cost by all-subset discrimination of all possible outputs."""
    cells = [(i, j) for i, (_, u, _) in enumerate(rows) for j in range(len(u))]
    n = len(rows)
    m = len(cells)
    domain = []
    for i, j in cells:
        cap = rows[i][1][j]
        domain.append(range(cap + 1) if tag == ('interior',) else sorted({0, cap}))
    tables = list(product(*domain))
    allworlds = (1 << len(tables)) - 1
    subsets = range(1 << m)
    agreement = [{} for _ in cells]
    selected = {}
    outputs = {}
    pairs = []
    for r, table in enumerate(tables):
        priority = [row[0] for row in rows]
        cited = set()
        for b, (i, j) in enumerate(cells):
            v = table[b]
            agreement[b][v] = agreement[b].get(v, 0) | (1 << r)
            priority[i] = min(priority[i], rows[i][0] - v)
            if v >= rows[i][2][j]:
                cited.add((i, j))
        # Stable sorting preserves original order on priority ties.
        W = frozenset(sorted(range(n), key=priority.__getitem__, reverse=True)[:k])
        out = W, frozenset((i, j) for i, j in cited if i in W)
        selected[W] = selected.get(W, 0) | (1 << r)
        outputs[out] = outputs.get(out, 0) | (1 << r)
        pairs.append(out)
    weights = [1 + (7 * (i + 1) + 2 * j + b * b) % 9 for b, (i, j) in enumerate(cells)]
    price = [sum(w for b, w in enumerate(weights) if t & (1 << b)) for t in subsets]
    unit = [t.bit_count() for t in subsets]
    cases = []
    by_cost = [{}, {}]
    for r, table in enumerate(tables):
        out = pairs[r]
        W = out[0]
        # Compatible worlds = intersection of worlds agreeing on each read.
        compatible = [allworlds]
        for b, v in enumerate(table):
            mask = agreement[b][v]
            compatible.extend([u & mask for u in compatible])
        joint = [s for s in subsets if not compatible[s] & ~outputs[out]]
        sel = [s for s in subsets if not compatible[s] & ~selected[W]]
        # Citation uncertainty with row identities revealed separately.
        needed = sum(1 << b for b, (i, j) in enumerate(cells)
                     if i in W and len({v >= rows[i][2][j] for v in domain[b]}) > 1)
        records = []
        for z, cost in enumerate((unit, price)):
            amount = min(map(cost.__getitem__, joint))
            by_cost[z][amount] = by_cost[z].get(amount, 0) | (1 << r)
            first = min(map(cost.__getitem__, sel))
            seq = min(cost[s | needed] for s in sel if cost[s] == first)
            records.append((amount, first, seq))
        cases.append((compatible, joint, records))
    return cells, tables, pairs, cases, by_cost, unit, price, weights


def verify(rows, k, tag, counts):
    # Imports only for the implementation under test.
    from api import Request, lazy
    from api import certificates
    from checks import interval
    from checks import cheapest
    from api import parallel

    cells, tables, pairs, cases, by_cost, unit, price, weights = ref(rows, k, tag)
    pos = {e: 1 << b for b, e in enumerate(cells)}
    def bitmask(s):
        return sum(pos[e] for e in s)
    def matrix(v):
        data = [[] for _ in rows]
        for (i, j), x in zip(cells, v):
            data[i].append(x)
        return data
    a = [Request(*row) for row in rows]
    prices = [matrix([1]*len(cells)), matrix(weights)]
    h = min(k * max(map(lambda z: len(z[1]), rows)), len(rows)-k+1)
    counts['instances'] += 1
    checked_logs = set()
    for r, table in enumerate(tables):
        t = matrix(table)
        W, C = pairs[r]
        comp, joint, records = cases[r]
        counts['realizations'] += 1
        for z, costs in enumerate((unit, price)):
            proofs = certificates(a, k, t, prices[z])
            best, first, seq = records[z]
            got = tuple(costs[bitmask(proofs[b])] for b in ('joint', 'sel', 'seq'))
            assert got == records[z], (rows, k, table, got, records[z])
            assert bitmask(proofs['joint']) in joint and bitmask(proofs['seq']) in joint
            assert seq <= 2 * best
            counts['theorem2'] += 1
            if not z and best:
                assert seq * h <= (2*h-1) * best
                counts['corollary4_positive'] += 1
                if tag and tag[0] == 'tight' and all(
                        v == (0 if i < k else 5) for (i, j), v in zip(cells, table)):
                    target = min(k*tag[1], len(rows)-k+1)
                    assert (best, seq) == (target, 2*target-1)
                    counts['corollary4_tight'] += 1
        def read(i,j):
            return t[i][j]
        serial = lazy(a, k, read)
        result, batches = parallel(a, k, read, 2 + r % 4)
        assert serial.ids == result.ids == W and serial.quotes == result.quotes
        assert {(i,j) for i in W for j in result.quotes[i]} == C
        assert set(serial.calls) == set(result.calls)
        assert len(result.calls) == len(set(result.calls))
        counts['theorem9'] += 1
        # Can a compatible world have different true minimum cost?
        conflict = ~by_cost[0][records[0][0]]
        unique = {s for s in joint if not comp[s] & conflict}
        checked_easy = False
        for s in joint:
            # Keep ALL nontrivial extensions plus one easy control per table.
            if s in unique:
                if checked_easy:
                    continue
                checked_easy = True
            seen = {e: v for e, v in zip(cells, table) if pos[e] & s}
            if (s, comp[s]) not in checked_logs:
                checked_logs.add((s, comp[s]))
                for z, costs in enumerate((unit, price)):
                    lo, hi, sub = interval(a, k, prices[z], seen, W)
                    possible = [x for x, worlds in by_cost[z].items() if comp[s] & worlds]
                    assert (lo, hi) == (min(possible), max(possible))
                    assert min(costs[u] for u in joint if (u | s) == s) == hi
                    assert bitmask(sub) in joint and sub <= seen.keys() and costs[bitmask(sub)] == hi
                    counts['theorem5'] += 1
            add = cheapest(a, k, t, seen, W)
            assert not add & seen.keys() and (s | bitmask(add)) in unique
            expected = min(unit[u]-unit[s] for u in unique if (s | u) == u)
            assert expected == len(add), (rows, k, table, s, expected, add)
            counts['theorem6'] += 1
            counts['extra_%d' % expected] += 1
            if expected:
                counts['theorem6_nonzero'] += 1
                if any(i in W for i,j in add) and any(i not in W for i,j in add):
                    counts['extra_both_sides'] += 1
    counts['distinct_logs'] += len(checked_logs)


def main():
    if not __debug__:
        raise RuntimeError('Use Python without -O')
    counts = Counter()
    for rows, k, tag in public_cases():
        verify(rows, k, tag, counts)
    print(json.dumps(counts, sort_keys=True, indent=2))
    return counts


if __name__ == '__main__':
    main()
