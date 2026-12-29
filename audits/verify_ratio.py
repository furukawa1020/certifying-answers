"""Recompute the sharp ratio tests without importing the audit implementation.

Run with Python 3.11+ and assertions enabled. No data files required.
"""
from collections import Counter, defaultdict
from itertools import accumulate, combinations_with_replacement, product
import json


def partitions(n, prefix=()):
    """All ways to partition n positions, labeled by order of first use."""
    if len(prefix) == n:
        yield prefix
        return
    for label in range(max(prefix, default=-1)+2):
        yield from partitions(n, prefix+(label,))


def cases():
    # Every distribution of 1-3 unit-cap positions over 2 or 3 candidates,
    # all normalized binary bases, every flag-enable pattern and nonempty cut.
    for n in (2, 3):
        for size in (1, 2, 3):
            for placement in combinations_with_replacement(range(n), size):
                widths = tuple(placement.count(i) for i in range(n))
                for base in product((0, 1), repeat=n):
                    if min(base) != 0:
                        continue
                    for theta in product((1, 2), repeat=size):
                        for k in range(1, n):
                            yield widths, base, k, (1,)*size, theta
    # Larger rows, mixed flags, heterogeneous bounds, four-way ties.
    for widths in ((2, 2), (3, 1), (1, 3), (2, 1, 1), (1, 2, 1), (1, 1, 2), (1, 1, 1, 1)):
        n = len(widths)
        for base in ((0,)*n, (1,)+(0,)*(n-1), (0,)*(n-1)+(1,)):
            for caps, theta in (((1,)*4, (2,)*4), ((1,2,1,1), (1,1,2,2)), ((1,)*4, (1,)*4)):
                for k in range(1, n):
                    yield widths, base, k, caps, theta


def output(rows, base, k, theta, scores):
    """Stable ranking and flags expressed with global item indices."""
    ranked = sorted(range(len(rows)), key=lambda i:
                    max((scores[j] for j in rows[i]), default=0) - base[i])
    return tuple((i, tuple(j for j in rows[i] if scores[j] >= theta[j]))
                 for i in sorted(ranked[:k]))


def check_policy(c, widths, base, k, caps, theta):
    n, size = len(widths), len(caps)
    m = max(widths)
    denominator = size+1
    base = [v*denominator for v in base]
    theta = [v*denominator for v in theta]
    rows = [range(end-w, end) for w, end in zip(widths, accumulate(widths))]
    # Bit t represents table t. 'match[j][v]' contains all tables whose j
    # equals v. 'family[y]' contains exactly the tables producing result y.
    match = [[0]*(cap*denominator+1) for cap in caps]
    family = defaultdict(int)
    tables = []
    for x in product(*(range(len(column)) for column in match)):
        y = output(rows, base, k, theta, x)
        bit = 1 << len(tables)
        tables.append((x, y))
        family[y] |= bit
        for column, value in zip(match, x):
            column[value] |= bit
    masks = sorted(range(1 << size), key=int.bit_count)
    layouts = []
    for parts in product(*(partitions(w) for w in widths)):
        g = max(len(set(p)) for p in parts)
        source = [(i, group) for i, part in enumerate(parts) for group in part]
        logs = [frozenset(s for j, s in enumerate(source) if mask & 1 << j)
                for mask in range(1 << size)]
        layouts.append((g, logs))
    profiles = defaultdict(list)
    all_tables = (1 << len(tables))-1
    for x, y in tables:
        other = all_tables ^ family[y]
        # For any set of observed items, find *all* contrary completions
        # consistent with those observations by intersecting bit vectors.
        contrary = [other] * (1 << size)
        valid = []
        for mask in masks:
            if mask:
                bit = mask & -mask
                j = bit.bit_length()-1
                contrary[mask] = contrary[mask ^ bit] & match[j][x[j]]
            if not contrary[mask]:
                valid.append(mask)
        profiles[y].append(valid)
    c['policies'] += 1
    c['gridded_tables'] += len(tables)
    c['table_subset_tests'] += len(tables) * len(masks)
    c['output_families'] += len(family)
    for y, family_masks in profiles.items():
        selected = sum(1 << j for i, _ in y for j in rows[i])
        for g, logs in layouts:
            # Each public record maps to the cheapest realizable private
            # evidence on this table. Keep common records at worst-case cost.
            common = None
            for valid in family_masks:
                prices = {}
                for mask in valid:
                    prices.setdefault(logs[mask], mask.bit_count())
                if common is None:
                    common = prices
                else:
                    common = {log: max(cost, prices[log]) for log, cost in common.items()
                              if log in prices}
            uniform = min(common.values())
            c['output_partition_families'] += 1
            factor = max(k*m+g, 1+g*(n-k))
            for valid in family_masks:
                local = valid[0].bit_count()
                c['table_partition_comparisons'] += 1
                assert local <= uniform <= factor*local
                if local == 0:
                    c['zero_cost'] += 1
                    continue
                if uniform == factor*local:
                    c['sharp_positive'] += 1
                # Inspect every cheapest certificate, including ties.
                for mask in valid:
                    if mask.bit_count() > local:
                        break
                    a = (mask & selected).bit_count()
                    b = local-a
                    if b == 0:
                        assert uniform <= a + g*(n-k)
                        c['cheapest_selected_only'] += 1
                    elif a == 0:
                        assert uniform <= k*m + g*b
                        c['cheapest_rejected_only'] += 1
                    else:
                        assert uniform <= k*m + g*(n-k)
                        c['cheapest_both'] += 1


def sharp(k, n, m, g, side):
    """Construct one family and test its lower and upper bound witnesses.

    To avoid enumerating 2**61 masks or more, use explicit one-item
    adversaries on each claimed position. An unrestricted singleton is
    checked against the most unfavorable *unseen* endpoint completion.
    """
    if side == 'rejected':
        widths = [m]*k + [g] + [0]*(n-k-1)
        base = [4]*k + [3] + [0]*(n-k-1)
        j_star = k*m
        wanted = k*m + g
    else:
        widths = [0]*(k-1) + [1] + [g]*(n-k)
        base = [5]*(k-1) + [4] + [3]*(n-k)
        j_star = 0
        wanted = 1 + g*(n-k)
    rows = [range(end-w, end) for w, end in zip(widths, accumulate(widths))]
    total = sum(widths)
    theta = [4]*total   # all caps equal 3, no flags
    value = lambda x: output(rows, base, k, theta, x)
    x = [0]*total
    if side == 'rejected':
        x[j_star] = 3
    y = value(x)
    assert tuple(i for i, _ in y) == tuple(range(k))
    worst = [3 if i < k else 0 for i in range(n) for _ in rows[i]]
    assert value(worst) != y
    worst[j_star] = x[j_star]
    assert value(worst) == y
    # Every selected position is simultaneously indispensable here.
    zero = [0]*total
    assert value(zero) == y
    rejections = [i for i in range(k, n) if rows[i]]
    for i in range(k):
        for j in rows[i]:
            test = zero.copy()
            test[j] = 3
            assert value(test) != y
    # Rejected positions each have their own source. Every such source
    # must appear even on 'zero', since another compatible table forces it.
    for i in rejections:
        for j in rows[i]:
            test = [0]*total
            test[rows[k-1][0]] = 3
            for r in rejections:
                test[rows[r][0] if r != i else j] = 3
            assert value(test) == y
            test[j] = 0
            assert value(test) != y
    # Inspecting every position is a matching public plan.
    assert total == wanted
    return wanted


def run():
    if not __debug__:
        raise SystemExit('Enable assertions (omit -O).')
    count = Counter()
    for policy in cases():
        check_policy(count, *policy)
    sharp_count = 0
    for n in range(2, 11):
        for k in range(1, n):
            for m in range(1, 8):
                for g in range(1, m+1):
                    first = sharp(k,n,m,g,'rejected')
                    second = sharp(k,n,m,g,'selected')
                    assert max(first, second) == max(k*m + g, 1 + g*(n-k))
                    sharp_count += 2
    examples = []
    for k,n,m,g,side in [(20,21,3,1,'rejected'), (1,11,3,3,'selected')]:
        examples.append(dict(k=k,N=n,m=m,g=g,side_of_single_check=side,
                             local=1,uniform=sharp(k,n,m,g,side)))
    print(json.dumps(dict(exhaustive=count, explicit_witness_families=sharp_count,
                          additional_examples=examples, violations=0),
                     indent=2,sort_keys=True))


if __name__ == '__main__':
    run()
