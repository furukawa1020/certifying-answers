"""Offline certificates for top-k row identities and their exact citations.

An input row has attributes base, bounds and thresholds as in methods.Request.
A cell value t[i][j] is in [0, bounds[j]], a citation is emitted at or above
thresholds[j], and ties between rows prefer the lower row index. The complete
realization t is used here only as a hindsight comparator.

Use positive integers or fractions for exact price ties. Floating prices are
interpreted as the rational numbers encoded by the supplied binary floats.
The sorting bound is O((M+N) log(M+N)) in the comparison/arithmetic model.
"""
from collections import defaultdict
from fractions import Fraction
from math import inf, isfinite
from numbers import Integral


def _key(a, i, x):
    return a[i].base - x, -i


def _price(x):
    # Avoid cumulative float cancellation at events with tied prices.
    if isinstance(x, Integral):
        result = int(x)
    else:
        result = Fraction(*x.as_integer_ratio()) if hasattr(x, 'as_integer_ratio') else Fraction(x)
    if result <= 0:
        raise ValueError("Each query price must be strictly positive.")
    return result


def _input(a, k, t, c):
    if len(a) != len(t) or len(a) != len(c) or not 1 <= k <= len(a):
        raise ValueError("Invalid row count or k.")
    for row, values, prices in zip(a, t, c):
        if not (len(row.bounds) == len(row.thresholds) == len(prices) == len(values)):
            raise ValueError("Row length mismatch.")
        if not isfinite(row.base):
            raise ValueError("Invalid base score.")
        for x, u, th in zip(values, row.bounds, row.thresholds):
            if not (isfinite(u) and 0 <= x <= u and th > 0):
                raise ValueError("Each value needs a finite enclosing cap and a positive threshold.")
    prices = [tuple(map(_price, row)) for row in c]
    actual = [_key(a, i, max(v, default=0)) for i, v in enumerate(t)]
    order = sorted(range(len(a)), key=actual.__getitem__, reverse=True)
    win, lose = order[:k], order[k:]
    lo = actual[lose[0]] if lose else (-inf, 0)
    hi = actual[win[-1]]
    return prices, win, lose, lo, hi


def _cuts(a, k, t, c):
    """Sweep the two cost functions, retaining the first/last cheapest cuts."""
    prices, win, lose, lo, hi = _input(a, k, t, c)
    cite = {(i, j) for i in win for j, u in enumerate(a[i].bounds)
            if u >= a[i].thresholds[j]}
    # Each key stores the changes in selection cost and in citation overlap.
    delta = defaultdict(lambda: [0, 0])
    delta[lo]  # even an empty table has this cut
    for i in win:
        for j, u in enumerate(a[i].bounds):
            key = _key(a, i, u)
            if key < hi:
                event = delta[max(key, lo)]
                event[0] += prices[i][j]
                if (i, j) in cite:
                    event[1] += prices[i][j]

    # A loser can be excluded by any one witness crossing the cut, or for
    # free if its optimistic key already loses. Each row has an offer at lo.
    for i in lose:
        offers = [(_key(a, i, x), prices[i][j]) for j, x in enumerate(t[i])]
        offers.append((_key(a, i, 0), 0))
        prev = None
        for key, price in sorted(offers):
            if key >= hi:
                break
            if prev is None or price < prev:
                delta[max(key, lo)][0] += price if prev is None else price - prev
                prev = price

    total_cit = sum(prices[i][j] for i, j in cite)
    sel = overlap = 0
    first = last = best_joint = None
    min_sel = min_joint = None
    for p, (move, shared) in sorted(delta.items()):
        sel += move
        overlap += shared
        joint = sel + total_cit - overlap
        if min_sel is None or sel < min_sel:
            min_sel = sel
            first = last = p
        elif sel == min_sel:
            last = p
        if min_joint is None or joint < min_joint:
            min_joint, best_joint = joint, p

    # At a fixed selection optimum the extra cost is total_cit - overlap,
    # nonincreasing with p. All cheapest loser choices have zero overlap.
    return prices, win, lose, cite, first, last, best_joint


def certificates(a, k, t, c, *, worst_tie=False):
    """Return explicit minimum-price observation sets as (row, cell) pairs.

    sel   Cheapest selection certificate. Ties minimize remaining citation
          cost by default, or maximize it when worst_tie=True.
    cite  Mandatory citation cells for the realized winners provided as
          external row names, with the full independent box of cell values.
    seq   Union of sel and cite. A cell is charged at most once.
    joint Cheapest certificate fixing both selection and citations.

    The ratio cost(seq)/cost(joint) is undefined if cost(joint) is zero,
    in which case cost(seq) is zero as well.
    """
    prices, win, lose, cite, first, last, best_joint = _cuts(a, k, t, c)

    def selection_at(p):
        needed = {(i, j) for i in win for j, u in enumerate(a[i].bounds)
                  if _key(a, i, u) <= p}
        for i in lose:
            if _key(a, i, 0) > p:
                _, j = min((prices[i][j], j) for j, x in enumerate(t[i])
                           if _key(a, i, x) <= p)
                needed.add((i, j))
        return needed

    sel = selection_at(first if worst_tie else last)
    return dict(sel=sel, cite=cite, seq=sel | cite,
                joint=selection_at(best_joint) | cite)


def certifies(a, k, t, cells, *, joint=True):
    """Check a returned set directly with adversarial endpoint completions."""
    n = len(a)
    order = sorted(range(n), key=lambda i: _key(a, i, max(t[i], default=0)), reverse=True)
    win, lose = order[:k], order[k:]
    if joint and any(u >= a[i].thresholds[j] and (i, j) not in cells
                     for i in win for j, u in enumerate(a[i].bounds)):
        return False
    if not lose:
        return True
    pessimistic = min(_key(a, i, max((t[i][j] if (i, j) in cells else u
                               for j, u in enumerate(a[i].bounds)), default=0)) for i in win)
    optimistic = max(_key(a, i, max((v for j, v in enumerate(t[i])
                               if (i, j) in cells), default=0)) for i in lose)
    return pessimistic > optimistic
