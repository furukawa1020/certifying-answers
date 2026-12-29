"""Small exact checks that do not require the original models or corpus."""
from itertools import product
from random import Random
import unittest

import check
from methods import Request, brute, lazy, price
from optimal import certificates
from replay import load, pointwise, run_policy, breakdown


class CertificateTests(unittest.TestCase):
    def test_every_log_entry_matters(self):
        policy, records, output = map(check.read, ("policy.json", "log.json", "selected.json"))
        self.assertEqual(check.verify(policy, records, output)["minimum"], 277)
        for p in range(len(records)):
            with self.assertRaises(ValueError):
                check.verify(policy, records[:p] + records[p + 1:], output)

    def test_half_threshold(self):
        policy, data = load("policy.json"), load("scores.json")
        expected = {
            (108, 1): (41, 15, 2, 2, 0, 0, 73, 20),
            (108, .5): (41, 6, 9, 4, 9, 2, 165, 19),
            (135, 1): (59, 20, 3, 8, 0, 0, 98, 27),
            (135, .5): (59, 6, 10, 15, 14, 7, 214, 24),
        }
        for k in (108, 135):
            for factor in (1, .5):
                a, t = pointwise(policy, data, "lm", factor)
                result, costs = run_policy(a, t, k)
                self.assertEqual(breakdown(policy, data, factor, result), expected[k, factor])
                if factor == 1:
                    old_ids = result.ids
                    if k == 135:
                        barred = {(i, j) for i, r in enumerate(policy["rows"])
                                  for j, u in enumerate(r["caps"]) if u < policy["threshold"]}
                        positive = {(i, j) for i, j in barred if j in data[i]["yes"]}
                        needed = {(i, j) for i, j in positive
                                  if policy["rows"][i]["lines"][j] in data[i]["required"]}
                        self.assertEqual((len(barred), len(positive), len(needed)), (1499, 215, 8))
                else:
                    self.assertEqual(old_ids, result.ids)

    def test_joint_examples(self):
        k, m = 20, 3
        for sharp in (False, True):
            lengths = [m] * k + [m if sharp else 1]
            a = [Request(10 if i < k else 8, (5,) * n, (10,) * n)
                 for i, n in enumerate(lengths)]
            t = [[0] * n for n in lengths]
            t[k][0] = 5
            if sharp:
                t[0][0] = 5
            result, costs = run_policy(a, t, k)
            self.assertEqual((costs[3], costs[4], costs[-1]), (63 if sharp else 60, 2, 1))
            if sharp:
                prices = [[5] * m for _ in a]
                prices[k][0] = 1
                optimal = certificates(a, k, t, prices)["joint"]
                self.assertEqual(optimal, {(k, 0)})
                self.assertEqual(sum(prices[i][j] for i, j in result.calls), 311)

    def test_weighted_minimum_by_direct_enumeration(self):
        rng = Random(732)
        for _ in range(48):
            k = rng.choice((1, 2))
            a = [Request(rng.randrange(1, 5), (2, 2), tuple(rng.choices([1, 2, 3], k=2)))
                 for _ in range(2)]
            t = [rng.choices(range(3), k=2) for _ in a]
            prices = [rng.choices(range(1, 5), k=2) for _ in a]
            cells = list(product(range(2), repeat=2))
            cost = lambda pairs: sum(prices[i][j] for i, j in pairs)

            def output(values):
                r = brute(a, k, lambda i, j: values[2*i+j])
                return r.ids, r.quotes

            actual = [t[i][j] for i, j in cells]
            target = output(actual)
            # A certificate must intersect every set of changes that alters the output.
            changes = [{p for p in range(4) if world[p] != actual[p]}
                       for world in product(range(3), repeat=4) if output(world) != target]
            subsets = [{p for p in range(4) if mask >> p & 1} for mask in range(16)]
            optimum = min(cost(cells[p] for p in subset) for subset in subsets
                          if all(subset & change for change in changes))
            observed = certificates(a, k, t, prices)["joint"]
            self.assertEqual(cost(observed), optimum)
            self.assertTrue(all({cells.index(c) for c in observed} & diff for diff in changes))
            for run in (lazy(a, k, lambda i, j: t[i][j]),
                        price(a, k, prices, lambda i, j: t[i][j])[0]):
                self.assertEqual((run.ids, run.quotes), target)


if __name__ == "__main__":
    unittest.main()
