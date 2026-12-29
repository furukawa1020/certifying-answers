"""Public numerical replay of the four source-disjoint 7B tasks, Python 3.12.

Run python -B replay.py from this directory after the four tables are available.
No model calls, logits, prompts, answer strings or source documents are needed.
The archived g values are normalized once by the release process.

Per quota k is the number of replies selected *in each fold*. "full", "cap",
"positive_caps" and method costs count the full task, including rejected replies.
All gold and quality statistics concern selected replies. "represented" counts
conditional replies with any required line in the pool. "eligible" counts
required lines in the pool whose caps can reach the threshold. "pool_recall"
is hits/in_pool and "recall" is hits/required. Pooled rates use summed counts.
Targets are integers in percent. The legacy policy has no fitted target.
Zero-cap lines are removed before scheduling. The descriptive price_all_free
keeps them in the old tie order but charges only checks of positive caps.
"""
import argparse
from bisect import bisect_right, insort
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import io
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
TARGETS = (50, 70, 80, 90, 95, 100)
QUOTAS = (112, 167, 223, 279)
LEGACY = 0.0169565719497224
FILES = ("calibration", "folds", "pooled")


def ratio(n, d):
    return n / d if d else ""


def frozen_inputs(directory=DATA):
    """Reconstruct the four test and calibration views from numerical inputs."""
    requested = {f"fold{f}.json" for f in range(4)}
    manifest = directory / "tables.sha256"
    if not manifest.is_file():
        raise FileNotFoundError("Complete numerical tables are required. See README.md.")
    entries = [line.split() for line in manifest.read_text(encoding="ascii").splitlines()]
    assert len(entries) == 4 and {name for _, name in entries} == requested
    for digest, name in entries:
        assert sha256((directory / name).read_bytes()).hexdigest() == digest, name

    # Per-fold input counts are properties of the frozen training split.
    # Columns are sources, pairs, conditional questions, required and retrieved.
    expected = [(99, 3608, 47, 151, 33), (99, 3582, 62, 159, 61),
                (99, 3614, 54, 124, 36), (100, 3603, 65, 172, 47)]
    bank, scores, documents = {}, {}, set()
    evaluation = [{} for _ in range(4)]
    calibration = [{} for _ in range(4)]
    keys = {"i", "doc", "base", "correct", "gold", "absent", "bounds", "h", "h_cal", "g"}
    for f in range(4):
        rows = json.loads((directory / f"fold{f}.json").read_bytes())
        assert len(rows) == 279
        assert [r["i"] for r in rows] == sorted(r["i"] for r in rows)
        sources = set()
        for r in rows:
            assert set(r) == keys
            i = r["i"]
            assert type(i) is int and 0 <= i < 1116 and i not in bank
            assert type(r["doc"]) is int and 0 <= r["doc"] < 397
            sources.add(r["doc"])
            assert type(r["correct"]) is bool and math.isfinite(r["base"])
            size = len(r["bounds"])
            assert size > 0 and type(r["absent"]) is int and r["absent"] >= 0
            for key in ("bounds", "h", "h_cal", "g"):
                assert len(r[key]) == size
                assert all(type(x) in (float, int) and 0 <= x <= 1 for x in r[key])
            assert all(x > 0 for x in r["g"])
            assert all(type(j) is int and 0 <= j < size for j in r["gold"])
            assert r["gold"] == sorted(set(r["gold"]))
            scores.update({(i, j): value for j, value in enumerate(r["g"])})
            # Use candidate positions, not original line numbers. Negative local
            # indices count required lines outside the pool and can never match.
            required = r["gold"] + list(range(-r["absent"], 0))
            info = dict(indices=list(range(size)), required=required)
            bank[i] = dict(bounds=r["bounds"])
            evaluation[f][i] = dict(info, h=r["h"], base=r["base"], correct=r["correct"])
            calibration[(f-1) % 4][i] = dict(info, h=r["h_cal"])
        assert not sources.intersection(documents)
        documents.update(sources)
        counts = (len(sources), sum(len(r["g"]) for r in rows),
                  sum(bool(r["gold"] or r["absent"]) for r in rows),
                  sum(len(r["gold"]) + r["absent"] for r in rows),
                  sum(len(r["gold"]) for r in rows))
        assert counts == expected[f], (f, counts)

    assert len(documents) == 397 and len(bank) == 1116 and len(scores) == 14407
    tasks = []
    for f in range(4):
        assert set(calibration[f]) == set(evaluation[(f+1) % 4])
        info = dict(positive_calibration_cells=expected[(f+1) % 4][-1])
        tasks.append((calibration[f], evaluation[f], info))
    return bank, tasks, scores


def calibrations(f, rows, meta, scores):
    """Use the outer model's predictions on its calibration fold, never test h."""
    gold = [(r["h"][j], r["h"][j] * scores[i, j])
            for i, r in rows.items() for j, ln in enumerate(r["indices"])
            if ln in r["required"]]
    n = len(gold)
    assert n == meta["positive_calibration_cells"] and n > 0
    hs, tg = [sorted(col) for col in zip(*gold)]
    for target in TARGETS:
        b = n * (100 - target) // 200
        total = n * (100 - target) // 100
        for name, a, theta, rank in (("screened", hs[b], tg[b], b),
                                     ("unscreened", 0, tg[total], total),
                                     ("same_theta", 0, tg[b], b)):
            assert theta > 0 and (a > 0 or name != "screened")
            # Count failures on each test separately, including their overlap.
            low_h = sum(h < a for h, t in gold)
            low_t = sum(t < theta for h, t in gold)
            both = sum(h < a and t < theta for h, t in gold)
            hits = n - low_h - low_t + both
            assert low_h <= b and low_t <= rank and 100 * hits >= n * target
            yield dict(policy=name, target=target, fold=f, calibration_fold=(f + 1) % 4,
                       n=n, b=b, theta_rank=rank+1, a=a, theta=theta,
                       low_h=low_h, low_score=low_t, both=both, hits=hits, recall=hits/n)
    yield dict(policy="legacy", target="", fold=f, calibration_fold="",
               n="", b="", theta_rank="", a=0, theta=LEGACY,
               low_h="", low_score="", both="", hits="", recall="")


def selection(base, cap, score, k, mode, warm=()):
    """Interval selection with the cheapest provisional key updated in a sorted list.

    At unit prices each residual is one or zero. 'free' is the set of lines
    whose residual is zero. A blocking set containing a free line pays zero.
    Ties favor the largest-cap line of the weakest provisional reply, then
    increasing candidate position, preserving bank order after removing zeros.
    """
    last = {i: 0.0 for i in base}
    live = {i: [] for i in base}
    seen, free = set(warm), set()
    for key, bound in cap.items():
        i, j = key
        if key in seen:
            last[i] = max(last[i], score[key])
        elif bound > 0 or mode == "price_all_free":
            live[i].append(key)
    for ls in live.values():
        ls.sort(key=lambda x: (cap[x], x[1]))
    # Increasing (penalty - base, index), so smaller keys are preferred.
    def best(i):
        return last[i] - base[i], i
    def worst(i):
        top = cap[live[i][-1]] if live[i] else 0.0
        return max(top, last[i]) - base[i], i
    ranking = sorted(best(i) for i in base)
    lower = {i: worst(i) for i in base}
    while k < len(base):
        d = ranking[k][1]
        b = max(lower[i] for _, i in ranking[:k])[1]
        if lower[b] < ranking[k]:
            break
        z = live[b][-1]
        pick = z
        if mode != "joint":
            other = b if lower[d] < lower[b] else d
            block = [z] + sorted(x for x in live[other] if x != z)
            if any(x in free for x in block):
                pick = next(x for x in block if x in free)
            else:
                free.update(block)
        i = pick[0]
        ranking.remove(best(i))
        live[i].remove(pick)
        assert pick not in seen
        seen.add(pick)
        last[i] = max(last[i], score[pick])
        lower[i] = worst(i)
        insort(ranking, best(i))
    return {i for _, i in ranking[:k]}, seen


def cheapest(base, cap, score, selected, theta):
    """Unit cost. Rejection cost only falls at a rejected reply's base key.

    Evaluate those cuts and the leftmost feasible one. At each cut, find
    the actual witness lines and verify the resulting separating certificate.
    """
    reject = set(base) - selected
    by_reply = defaultdict(list)
    for key in cap:
        by_reply[key[0]].append(key)
    def key(i, penalty):
        return base[i] - penalty, -i
    truth = {i: key(i, max((score[x] for x in by_reply[i]), default=0.0)) for i in base}
    lo = max((truth[i] for i in reject), default=(-math.inf, 0))
    hi = min(truth[i] for i in selected)
    assert lo < hi
    ranks = sorted(key(i, 0) for i in reject)
    events = sorted(key(i, cap[x]) for i in selected for x in by_reply[i] if cap[x] < theta)
    need = {x for x in cap if x[0] in selected and cap[x] >= theta}
    cuts = [lo] + [p for p in ranks if lo < p < hi]
    minimum, cut = min((len(need) + bisect_right(events, p) + len(ranks) - bisect_right(ranks, p), p)
                       for p in cuts)
    for i in selected:
        need.update(x for x in by_reply[i] if key(i, cap[x]) <= cut)
        assert all(key(i, score[x] if x in need else cap[x]) > cut for x in by_reply[i])
    for i in reject:
        if key(i, 0) > cut:
            need.add(next(x for x in by_reply[i] if key(i, score[x]) <= cut))
    assert len(need) == minimum and all(cap[x] > 0 for x in need)
    return minimum


def evaluate(bank, test, g, spec, k):
    theta = spec["theta"]
    base = {i: r["base"] for i, r in test.items()}
    cap = {(i, j): (bank[i]["bounds"][j] if spec["policy"] == "legacy"
                    else h if h >= spec["a"] else 0.0)
           for i, r in test.items() for j, h in enumerate(r["h"])}
    t = {x: cap[x] * g[x] for x in cap}
    assert all(0 <= t[x] <= cap[x] <= 1 for x in cap)
    qualifying = {x for x in cap if cap[x] >= theta}
    full_order = sorted(test, key=lambda i: (max(t[i,j] for j in range(len(test[i]["indices"]))) - base[i], i))
    selected = set(full_order[:k])
    chosen_pairs = {x for x in cap if x[0] in selected}
    mandatory = qualifying & chosen_pairs
    cited = {x for x in chosen_pairs if t[x] >= theta}
    cap_rank = {i: 0.0 for i in test}
    for x in qualifying:
        cap_rank[x[0]] = max(cap_rank[x[0]], t[x])
    initial = set(sorted(test, key=lambda i: (cap_rank[i] - base[i], i))[:k])
    stats = dict(full=len(cap), positive_caps=sum(u > 0 for u in cap.values()),
                 cap=len(qualifying), swaps=len(selected-initial), cap_disagrees=int(initial != selected),
                 mandatory=len(mandatory))
    opt = cheapest(base, cap, t, selected, theta)
    stats["opt"] = opt
    for mode in ("joint", "repair", "price", "price_all_free"):
        warm = qualifying if mode == "repair" else ()
        ids, seen = selection(base, cap, t, k, "joint" if mode == "repair" else mode, warm)
        assert ids == selected
        seen.update(mandatory)
        assert {x for x in seen if x[0] in ids and t[x] >= theta} == cited
        paid = {x for x in seen if cap[x] > 0}
        if mode == "price_all_free":
            stats["price_all"] = len(seen)
        else:
            assert seen == paid
        assert opt <= len(paid) <= stats["positive_caps"]
        stats[mode] = len(paid)
    stats["selected"] = len(selected)
    counts = Counter()
    for i in selected:
        d = test[i]
        gold = set(d["required"])
        lines = d["indices"]
        possible = {n for j, n in enumerate(lines) if cap[i, j] >= theta}
        got = {n for j, n in enumerate(lines) if t[i, j] >= theta}
        correct = d["correct"]
        counts.update(conditional=int(bool(gold)), represented=int(bool(gold.intersection(lines))),
                      all_in_pool=int(bool(gold) and gold.issubset(lines)),
                      all_eligible=int(bool(gold) and gold <= possible),
                      required=len(gold), in_pool=len(gold.intersection(lines)),
                      positive_gold=sum(n in gold and cap[i,j] > 0 for j,n in enumerate(lines)),
                      eligible=len(gold & possible), hits=len(gold & got), extra=len(got - gold),
                      replies_with_extra=int(bool(got - gold)), omitted=int(bool(gold - got)),
                      strict=int(correct and got == gold), binary=int(correct),
                      no_citations=int(correct and not gold),
                      conditional_strict=int(correct and bool(gold) and got == gold))
    stats.update(counts)
    assert stats["hits"] <= stats["eligible"] <= stats["positive_gold"] <= stats["in_pool"] <= stats["required"]
    assert stats["hits"] + stats["extra"] == len(cited)
    return stats


def metrics(counts):
    return dict(counts,
                candidate_recall=ratio(counts["in_pool"], counts["required"]),
                eligible_in_pool=ratio(counts["eligible"], counts["in_pool"]),
                pool_recall=ratio(counts["hits"], counts["in_pool"]),
                recall=ratio(counts["hits"], counts["required"]),
                saved_full=counts["full"] - counts["joint"],
                saved_repair=counts["repair"] - counts["joint"],
                savings_full=ratio(counts["full"]-counts["joint"], counts["full"]),
                savings_repair=ratio(counts["repair"]-counts["joint"], counts["repair"]))


def reports(bank, tasks, scores):
    calibration, folds, pooled = [], [], []
    aggregate = defaultdict(Counter)
    for f, (cal, test, info) in enumerate(tasks):
        specs = list(calibrations(f, cal, info, scores))
        calibration.extend(specs)
        for spec in specs:
            for k in QUOTAS:
                policy, target = spec["policy"], spec["target"]
                counts = evaluate(bank, test, scores, spec, k)
                aggregate[(policy, target, k)].update(counts)
                folds.append(dict(policy=policy, target=target, fold=f, k=k, **metrics(counts)))
    for (policy, target, k), counts in aggregate.items():
        assert counts["selected"] == 4*k and counts["full"] == 14407
        pooled.append(dict(policy=policy, target=target, fold="all", k=k, **metrics(counts)))
    assert (len(calibration), len(folds), len(pooled)) == (76, 304, 76)
    return calibration, folds, pooled


def export(path, rows, verify):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    data = buf.getvalue().encode()
    if verify:
        assert path.read_bytes() == data, path
    else:
        path.parent.mkdir(exist_ok=True, parents=True)
        tmp = path.with_suffix(".csv.part")
        tmp.write_bytes(data)
        tmp.replace(path)
    print(path.name, len(rows), "rows", sha256(data).hexdigest())


def main():
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DATA)
    p.add_argument("--out", type=Path, default=HERE / "results")
    p.add_argument("--verify", action="store_true", help="Compare existing CSVs without changing them.")
    args = p.parse_args()
    bank, tasks, scores = frozen_inputs(args.data)
    print("Verified 14,407 pairs, 1,116 replies and 397 disjoint source groups.")
    rows = reports(bank, tasks, scores)
    for name, records in zip(FILES, rows):
        export(args.out / (name + ".csv"), records, args.verify)
    for r in rows[2]:
        if r["policy"] == "screened" and r["target"] == 90:
            print("Primary", r)


if __name__ == "__main__":
    main()
