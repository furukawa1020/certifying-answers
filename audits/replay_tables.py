"""Print checklist costs and maximum-item guesses from frozen scores, without model inference.

Use Python 3.12 with assertions enabled. k applies separately to each input batch.
All positions, including ties in guessed items, follow the archived order.
"""
from collections import Counter, defaultdict
import csv
from decimal import Decimal
from fractions import Fraction
import json
from pathlib import Path
import sys

from universal import BOTTOM, Public, checklist, plan

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def batches():
    """Each batch consists of public rows, stored scores and per-row group labels."""
    groups = json.loads((HERE / "sections.json").read_bytes())
    rules = json.loads((ROOT / "policy.json").read_bytes(), parse_float=Decimal)
    saved = json.loads((ROOT / "scores.json").read_bytes(), parse_float=Decimal)
    for engine in ("lm", "ce"):
        rows, scores = [], []
        for r, s in zip(rules["rows"], saved, strict=True):
            caps = tuple(map(Fraction, r["caps"]))
            flags = ((Fraction(rules["threshold"]),) * len(caps) if engine == "lm"
                     else tuple(Fraction(1 if j in s["ce_low"] else 5, 100)
                                for j in range(len(caps))))
            rows.append(Public(Fraction(r["base"]), caps, flags))
            scores.append(tuple(map(Fraction, s[engine])))
        yield "dev_" + engine, [27, 54, 81, 108, 135], [(rows, scores, groups["dev"])]

    # Reproduce the original binary64 multiplication before reading decimal scores.
    ext = ROOT / "extended"
    with (ext / "results/calibration.csv").open(encoding="utf8") as f:
        specs = {int(r["fold"]): r for r in csv.DictReader(f)
                 if r["policy"] == "screened" and r["target"] == "90"}
    folds = []
    for fold in range(4):
        rows, scores, labels = [], [], []
        spec = specs[fold]
        for r in json.loads((ext / f"data/fold{fold}.json").read_bytes()):
            cap = [v if v >= float(spec["a"]) else 0.0 for v in r["h"]]
            values = tuple(Fraction(str(u * v)) for u, v in zip(cap, r["g"], strict=True))
            rows.append(Public(Fraction(str(r["base"])), tuple(Fraction(str(u)) for u in cap),
                               (Fraction(spec["theta"]),) * len(cap)))
            scores.append(values)
            labels.append(groups["train"][r["i"]])
        folds.append((rows, scores, labels))
    yield "train_7b", [112, 167, 223, 279], folds

    claims = defaultdict(list)
    for line in (ROOT / "transfer/pairs.jsonl").read_bytes().splitlines():
        i, doc, _, _, _, score = json.loads(line, parse_float=Decimal)
        claims[i].append((doc, Fraction(score)))
    rows, scores, labels = [], [], []
    for _, pairs in sorted(claims.items()):
        rows.append(Public(1, (1,) * len(pairs), (Fraction(1, 2),) * len(pairs)))
        scores.append(tuple(s for _, s in pairs))
        labels.append(tuple(doc for doc, _ in pairs))
    yield "scifact", [240], [(rows, scores, labels)]


def rule_wide(rows, k):
    """Filter out items that cannot matter for any result at quota k."""
    def others(worst):
        if k == len(rows):
            return [BOTTOM] * k
        keys = [r.key(i, max(r.cap) if worst else 0) for i, r in enumerate(rows)]
        order = sorted(keys, reverse=True)
        return [order[k] if key >= order[k-1] else order[k-1] for key in keys]

    low, high = others(True), others(False)
    return [tuple(j for j, u in enumerate(r.cap) if u > 0 and r.key(i, 0) > low[i]
                  and (u >= r.th[j] or r.key(i, u) < high[i])) for i, r in enumerate(rows)]


def local(rows, scores, chosen, keys):
    """Minimum cost on this table. Keep all changes in the set of sufficient items."""
    lo = max((key for i, key in enumerate(keys) if i not in chosen), default=BOTTOM)
    hi = min(keys[i] for i in chosen)
    changes = Counter({lo: 0})
    count = 0
    for i, r in enumerate(rows):
        if i in chosen:
            for j, u in enumerate(r.cap):
                if u >= r.th[j]:
                    count += 1
                elif u > 0:
                    changes[r.key(i, u)] += 1
        else:
            count += 1
            changes[r.key(i, 0)] -= 1
            for v in scores[i]:
                changes[r.key(i, v)] += 0
    cuts = []
    for p in sorted(changes):
        if p >= hi:
            break
        count += changes[p]
        if p >= lo:
            cuts.append((count, p))
    best = min(cuts)[0]

    # At a fixed optimal cut, sufficient items on different rejections can be
    # chosen independently. Track the smallest and largest possible hit sums.
    first = None
    extremes = []
    for cost, p in cuts:
        if cost != best:
            continue
        stats = Counter(Local=best, Out=len(rows)-len(chosen), Named=0, Hits=0,
                        Caps=0, Both=0, gained=0, lost=0)
        least = most = 0
        for i, r in enumerate(rows):
            if i in chosen:
                continue
            top = max(scores[i])
            cap_guess = r.cap.index(max(r.cap))
            if r.key(i, 0) > p:
                opts = [j for j, v in enumerate(scores[i]) if r.key(i, v) <= p]
                stats["Named"] += 1
                stats["Hits"] += scores[i][opts[0]] == top
            else:
                opts = [cap_guess]
            hits = [scores[i][j] == top for j in opts]
            least += all(hits)
            most += any(hits)
            baseline = scores[i][cap_guess] == top
            stats["Caps"] += baseline
            stats["Both"] += hits[0]
            stats["gained"] += hits[0] and not baseline
            stats["lost"] += baseline and not hits[0]
        if first is None:
            first = stats
        extremes.append((least, most))
    first["min_hits"] = min(x for x, _ in extremes)
    first["max_hits"] = max(x for _, x in extremes)
    return first


def evaluate(rows, scores, labels, k):
    for r, vals, groups in zip(rows, scores, labels, strict=True):
        assert len(r.cap) == len(vals) == len(groups) == len(r.th)
        assert all(0 <= v <= u for v, u in zip(vals, r.cap))
    keys = [r.key(i, max(scores[i])) for i, r in enumerate(rows)]
    order = sorted(range(len(rows)), key=keys.__getitem__, reverse=True)
    chosen = {i: {j for j, v in enumerate(scores[i]) if v >= rows[i].th[j]}
              for i in order[:k]}
    pivotal = plan(rows, chosen)

    def check_count(positions, groups):
        seen = checklist(positions, chosen, scores, groups)
        low, high = [], []
        for i, r in enumerate(rows):
            items = set(seen[i])
            if i in chosen:
                assert all(j in items or u < r.th[j] for j, u in enumerate(r.cap))
                low.append(r.key(i, max(scores[i][j] if j in items else u
                                        for j, u in enumerate(r.cap))))
            else:
                high.append(r.key(i, max((scores[i][j] for j in items), default=0)))
        assert min(low) > max(high, default=BOTTOM)
        return sum(map(len, seen))

    full = [[j for j, u in enumerate(r.cap) if u > 0] for r in rows]
    result = local(rows, scores, chosen, keys)
    result.update(ID=check_count(pivotal, [[0]*len(r.cap) for r in rows]),
                  Group=check_count(pivotal, labels),
                  Item=check_count(pivotal, [range(len(r.cap)) for r in rows]),
                  selected_checks=sum(len(pivotal[i]) for i in chosen),
                  simple_group=check_count(full, labels),
                  rule_group=check_count(rule_wide(rows, k), labels))
    assert result["Local"] <= result["ID"] <= result["Group"] <= result["Item"]
    return result


def main():
    if not __debug__:
        raise SystemExit("Enable Python assertions.")
    writer = None
    for task, quotas, sets in batches():
        for k in quotas:
            total = Counter()
            for data in sets:
                total.update(evaluate(*data, k))
            row = dict(task=task, k=k, selected=k * len(sets), **total)
            if writer is None:
                writer = csv.DictWriter(sys.stdout, fieldnames=list(row), lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)


if __name__ == "__main__":
    main()
