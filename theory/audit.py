"""Replay First, Max, Nearest and the minimum extra checks in Appendix D."""
import csv
import json
from pathlib import Path

from api import Request, certificates, lazy
from checks import cheapest, finish, interval, largest, nearest
from methods import price
from replay import load, pointwise

HERE = Path(__file__).resolve().parent
PRIMARY = (40, 60, 80)


def datasets(policy):
    scores = load('scores.json')
    for engine in ('ce', 'lm'):
        yield (engine, *pointwise(policy, scores, engine, 1))
    # The CE values use the same order, bases and caps as the four published
    # source folds. Only the older, constant 0.05 threshold applies here.
    values = [json.loads(line) for line in (HERE / 'ce_values.jsonl').read_text().splitlines()]
    assert len(values) == 1116 and sum(map(len, values)) == 14_407
    used = set()
    for f in range(4):
        rows = load(f'extended/data/fold{f}.json')
        assert len(rows) == 279
        a, t = [], []
        for row in rows:
            i = row['i']
            assert i not in used and 0 <= i < len(values)
            used.add(i)
            caps = tuple(row['bounds'])
            assert len(values[i]) == len(caps) and all(0 <= x <= u for x, u in zip(values[i], caps))
            a.append(Request(row['base'], caps, (.05,) * len(caps)))
            t.append(values[i])
        yield f'f{f}', a, t
    assert len(used) == len(values)


def replay(a, t, k):
    unit = [[1] * len(row) for row in t]
    decision = lazy(a, k, lambda i, j: t[i][j])
    W = decision.ids
    initial = {p: t[p[0]][p[1]] for p in decision.calls}
    assert len(initial) == len(decision.calls)
    lo, hi, _ = interval(a, k, unit, initial, W)
    traces = []
    for rule in (finish, largest, nearest):
        seen = initial.copy()

        def pay(i, j):
            assert (i, j) not in seen
            seen[i, j] = t[i][j]
            return seen[i, j]

        if rule is nearest:
            trace = rule(a, k, dict(initial), W, pay)
        else:
            trace = rule(a, k, unit, dict(initial), W, pay)[3]
        assert list(seen)[len(initial):] == trace
        L, U, retained = interval(a, k, unit, seen, W)
        assert L == U
        traces.append(trace)

    # The oracle alone gets the complete matrix when choosing extra checks.
    best = cheapest(a, k, t, initial, W)
    chosen = {p: t[p[0]][p[1]] for p in best}
    opt = len(certificates(a, k, t, unit)['joint'])
    assert interval(a, k, unit, initial | chosen, W)[:2] == (opt, opt)
    assert min(map(len, traces)) >= len(best) and all(p not in initial for p in best)
    row = (len(initial), lo, hi, *map(len, traces), len(best), opt)
    return row, traces[-1], retained


def main():
    if not __debug__:
        raise RuntimeError('Run without -O or PYTHONOPTIMIZE.')
    policy = load('policy.json')
    with (HERE / 'audit_grid.csv').open(newline='') as f:
        saved = {(line['engine'], int(line['percent'])): line for line in csv.DictReader(f)}
    assert len(saved) == 54
    primary, other, price_paid = [], [], 0
    folds = {p: [] for p in (*PRIMARY, 100)}
    print('engine k Paid L U First Max Nearest Best Opt')
    for engine, a, t in datasets(policy):
        for pct in range(10, 101, 10):
            k = round(len(a) * pct / 100)
            row, path, retained = replay(a, t, k)
            if pct < 100:
                ref = saved['llm' if engine == 'lm' else engine, pct]
                assert int(ref['k']) == k and int(ref['main']) == (pct in PRIMARY)
                assert (row[0], *row[3:]) == tuple(int(ref[key]) for key in
                    ('decision', 'first', 'largest', 'nearest', 'minimum', 'retained'))
                (primary if pct in PRIMARY else other).append(row)
            if pct in PRIMARY:
                unit = [[1] * len(z) for z in t]
                paid, _ = price(a, k, unit, lambda i, j: t[i][j])
                log = {p: t[p[0]][p[1]] for p in paid.calls}
                assert interval(a, k, unit, log, paid.ids)[:2] == (row[-1], row[-1])
                price_paid += len(paid.calls)
            if pct in folds:
                if engine.startswith('f'):
                    folds[pct].append(row)
                else:
                    print(engine, k, *row)
            if engine == 'ce' and k == 108:
                assert row == (244, 236, 239, 4, 2, 1, 1, 239)
                (i, j), = path
                reply = policy['rows'][i]
                assert (reply['id'], reply['lines'][j]) == ('dev-254', 77)
                assert (i, j) not in retained

    for pct, rows in folds.items():
        assert len(rows) == 4
        print('CE-folds', round(279 * pct / 100), *map(sum, zip(*rows)))
    print('pool settings Paid First Max Nearest Best')
    for group, rows, expected in [('primary', primary, (18, 218, 185, 67, 63)),
                                  ('other', other, (36, 437, 503, 147, 138))]:
        paid = sum(r[0] for r in rows)
        counts = tuple(map(sum, zip(*(r[3:7] for r in rows))))
        assert (len(rows), *counts) == expected
        print(group, len(rows), paid, *counts)
    assert sum(r[0] for r in primary) == 2955
    assert sum(r[5] == r[6] for r in primary) == 15
    assert price_paid == 3200
    print('Nearest matched Best in 15/18 primary settings. Price used', price_paid, 'checks.')


if __name__ == '__main__':
    main()
