"""Offline comparison checks on the archived ConditionalQA development outputs."""
import csv
import json
from pathlib import Path
from statistics import mean, median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from methods import brute, cap_then_repair, lazy, price
from optimal import certificates, certifies
from replay import load, pointwise
from baselines import cas_mid, cas_pg, outsider, random_order, rowwise
from grouped import expand, grouped_scan, minimum_rows

QUOTAS = (54, 81, 108, 135)


def saved(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def compare(name, actual):
    with (HERE / name).open(encoding="utf-8", newline="") as stream:
        records = csv.reader(stream)
        fields = next(records)
        for row, values in zip(records, actual, strict=True):
            for key, want, got in zip(fields, row, values, strict=True):
                assert want == str(got), (name, values[:3], key, want, got)
    print(f"{name}: {len(actual)} records agree")


def cost_rows(a, t, lengths, k, engine, trials):
    """Rebuild one panel of Table 1 and Appendix C."""
    def read(i, j):
        return t[i][j]

    def bill(cells):
        return sum(lengths[i][j] for i, j in cells)

    ref = brute(a, k, read)
    cap, repair = cap_then_repair(a, k, read)
    joint = lazy(a, k, read)
    midpoint = cas_mid(a, k, read)
    assert midpoint.calls == joint.calls

    def count(output, allow_swaps=False):
        shared = ref.ids & output.ids
        assert all(ref.quotes[i] == output.quotes[i] for i in shared)
        assert allow_swaps or ref.ids == output.ids
        assert len(set(output.calls)) == len(output.calls)
        return len(output.calls), bill(output.calls), len(shared)

    def record(name, checks, tokens, matched):
        return [engine, k, name, checks, checks, checks, tokens, tokens, tokens, matched]

    for name, result in [("Full", ref), ("Cap", cap), ("Repair", repair),
                         ("Row", rowwise(a, k, read)), ("CAS-PG-T", cas_pg(a, k, read)),
                         ("Out", outsider(a, k, read))]:
        yield record(name, *count(result, name == "Cap"))

    costs = []
    for seed in range(100):
        n, tokens, matched = count(random_order(a, k, read, seed))
        trials.append([engine, k, seed, n, tokens, matched])
        costs.append((n, tokens))
    x, y = zip(*costs)
    yield [engine, k, "Random", mean(x), min(x), max(x), mean(y), min(y), max(y), k]
    yield record("CAS-midpoint", *count(midpoint))
    yield record("Joint", *count(joint))

    # The check and token panels optimize their respective prices separately.
    unit = [[1] * len(row) for row in t]
    panels = []
    for prices, charge in [(unit, len), (lengths, bill)]:
        live, _ = price(a, k, prices, read)
        count(live)
        opt = certificates(a, k, t, prices)
        cells = [live.calls, opt["seq"], opt["joint"]]
        assert all(certifies(a, k, t, set(c)) for c in cells)
        panels.append([charge(c) for c in cells])
    for method, checks, tokens in zip(("Price", "Seq", "Opt"), *panels, strict=True):
        yield record(method, checks, tokens, k)


def group(a, t, k):
    seen = set()

    def read(i):
        assert i not in seen
        seen.add(i)
        return t[i]

    chosen, cites, opened = grouped_scan(a, k, read)
    ref = brute(a, k, lambda i, j: t[i][j])
    assert (chosen, cites, opened) == (ref.ids, ref.quotes, seen)
    opt = minimum_rows(a, k, t)
    for subset in (opened, opt):
        assert certifies(a, k, t, expand(a, subset))
    assert len(opened) >= len(opt)
    return ref, opened, len(opt)


def citation_lines(out, i, policy):
    return {policy["rows"][i]["lines"][j] for j in out.quotes[i]}


def list_row(a, t, k, policy, gold, data):
    ref, first, opt = group(a, t, k)
    other, second, alt = group(a, [d["list_scores"] for d in data], k)
    common = ref.ids & other.ids
    same = sum(ref.quotes[i] == other.quotes[i] for i in common)

    def strict(out):
        return sum(data[i]["correct"] and citation_lines(out, i, policy) == set(gold[i]["required"])
                   for i in common)

    if k == 108:
        assert len(expand(a, first)) == 1342
    return [k, len(common), k-len(common), len(common)-same, same,
            len(first), opt, len(second), alt,
            sum(data[i]["list_tokens"] for i in second), len(expand(a, second)),
            sum(d["list_tokens"] for d in data), sum(map(len, t)),
            strict(ref), strict(other)]


def quality_rows(k, tables, policy, gold, data):
    required = [set(x["required"]) for x in gold]
    ids = range(len(data))

    def row(label, selected, cites):
        needs = [i for i in selected if required[i]]
        plain = [i for i in selected if not required[i]]

        def strict(group):
            return sum(data[i]["correct"] and required[i] == cites[i] for i in group)

        hits = sum(len(required[i] & cites[i]) for i in needs)
        total = sum(len(required[i]) for i in needs)
        return [k, label, len(needs), f"{hits}/{total}",
                sum(len(cites[i] - required[i]) for i in needs),
                sum(bool(required[i] - cites[i]) for i in needs), strict(needs),
                len(plain), sum(len(cites[i]) for i in plain), strict(plain),
                sum(data[i]["correct"] for i in selected), strict(selected)]

    ranked = sorted(ids, key=lambda i: (-data[i]["confidence"], i))[:k]
    yield row("No citations", ranked, [set() for _ in ids])
    yield row("Initial reply", ranked, [set(d["initial"]) for d in data])
    for key, label in [("ce", "CE"), ("lm", "LM"), ("list", "LM")]:
        a, t = tables[key]
        if key != "list":
            # Limit the ranking and citation decision to the generator's candidates.
            small = brute(a, k, lambda i, j: t[i][j] if policy["rows"][i]["lines"][j]
                          in data[i]["first_four"] else 0.0)
            yield row(label+", first four", small.ids,
                      {i: citation_lines(small, i, policy) for i in small.ids})
        ref = brute(a, k, lambda i, j: t[i][j])
        yield row(label+(", List" if key == "list" else ", expanded"), ref.ids,
                  {i: citation_lines(ref, i, policy) for i in ref.ids})


def timings(tables):
    record = saved("timings.json")
    packed = saved("packed.json")
    for key in ("ce", "lm"):
        a, t = tables[key]
        b = [r[key] for r in packed]
        for k in QUOTAS:
            normal = brute(a, k, lambda i, j: t[i][j])
            batch = brute(a, k, lambda i, j: b[i][j])
            joint = lazy(a, k, lambda i, j: b[i][j])
            assert (joint.ids, joint.quotes) == (batch.ids, batch.quotes)
            if k == 108:
                assert normal.ids == batch.ids
                changed = sum(normal.quotes[i] != batch.quotes[i] for i in normal.ids)
                assert changed == {"lm": 2, "ce": 3}[key]

    def ce(policy):
        times = [v["seconds"] for v in record["ce_repeats"] if v["policy"] == policy]
        assert len(times) == 3
        return median(times)

    full, joint, packed = [record[key] for key in ("full1", "joint1", "batched")]
    assert (full["fresh"], joint["fresh"]) == (52253, 14296)
    batches = record["lm_batches"]
    assert sum(x["pairs"] for x in batches) == packed["calls"] == 1883
    assert sum(x["fresh"] for x in batches) == packed["fresh"]
    assert abs(sum(x["seconds"] for x in batches) - packed["seconds"]) < 5
    ce_times = [ce("full"), ce("lazy"), record["ce_batch"]["seconds"]]
    lm_times = [r["seconds"] for r in (full, joint, packed)]
    for label, times, expected in [("CE", ce_times, [30.49, 4.33, 53.61]),
                                   ("LM", lm_times, [1109.13, 417.80, 1505.26])]:
        assert [round(t, 2) for t in times] == expected
        print(label, "Full, Joint, Packed Full (seconds)", *expected)
    draft = max(map(sum, record["draft_seconds_by_worker"]))
    assert round(draft, 2) == 540.53
    elapsed = [round(draft + r["seconds"]) for r in (full, joint)]
    assert elapsed == [1650, 958]
    assert round(record["list"]["seconds"], 1) == 844.5
    live = [record[name] for name in ("overlap_live", "barrier_live")]
    assert [round(x["seconds"], 2) for x in live] == [275.32, 386.79]
    print("Estimated LM stage sums, Full and Joint (seconds)", *elapsed)


def main():
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    policy, gold = load("policy.json"), load("scores.json")
    data = saved("inputs.json")
    assert len(policy["rows"]) == len(gold) == len(data) == 135
    tables = {e: pointwise(policy, gold, e, 1) for e in ("ce", "lm")}
    tables["list"] = tables["lm"][0], [d["list_scores"] for d in data]
    costs, trials, grouped, lists = [], [], [], []
    for engine in ("ce", "lm"):
        a, t = tables[engine]
        lengths = [d[engine+"_tokens"] for d in data]
        assert all(len(x) == len(y) for x, y in zip(t, lengths, strict=True))
        for k in QUOTAS:
            costs.extend(cost_rows(a, t, lengths, k, engine, trials))
            if engine == "lm":
                lists.append(list_row(a, t, k, policy, gold, data))
        for k in range(1, 136):
            _, opened, opt = group(a, t, k)
            grouped.append([engine, k, len(opened), opt])
    compare("costs.csv", costs)
    compare("seeds.csv", trials)
    compare("grouped.csv", grouped)
    compare("list.csv", lists)
    compare("quality.csv", [row for k in (108, 135)
                            for row in quality_rows(k, tables, policy, gold, data)])
    timings(tables)


if __name__ == "__main__":
    main()
