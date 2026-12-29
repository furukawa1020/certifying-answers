"""Replay the original pointwise scores. No models, downloads or training."""
from pathlib import Path
import argparse
import json

import check
from methods import Request, brute, cap_then_repair, lazy, price
from optimal import certificates, certifies

ROOT = Path(__file__).resolve().parent
# Cap, displaced replies, Repair, Joint, Price, Seq, Opt at the fixed thresholds.
EXPECTED = {
    "lm": {54: (384, 2, 413, 166, 170, 154, 154),
           81: (384, 1, 403, 212, 225, 198, 198),
           108: (384, 0, 384, 277, 304, 278, 277),
           135: (384, 0, 384, 384, 384, 384, 384)},
    "ce": {54: (303, 2, 331, 145, 168, 144, 144),
           81: (303, 0, 330, 202, 208, 194, 194),
           108: (303, 1, 313, 244, 251, 239, 239),
           135: (303, 0, 303, 303, 303, 303, 303)},
}


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def pointwise(policy, data, engine, factor):
    a, t = [], []
    for row, values in zip(policy["rows"], data, strict=True):
        caps = tuple(row["caps"])
        if engine == "lm":
            thresholds = (policy["threshold"] * factor,) * len(caps)
        else:
            thresholds = tuple(.01 if j in values["ce_low"] else .05
                               for j in range(len(caps)))
        a.append(Request(row["base"], caps, thresholds))
        t.append(values[engine])
        assert len(t[-1]) == len(caps)
    return a, t


def run_policy(a, t, k):
    def observe(i, j):
        return t[i][j]

    unit = [[1] * len(row) for row in t]
    ref = brute(a, k, observe)
    cap, repaired = cap_then_repair(a, k, observe)
    joint = lazy(a, k, observe)
    priced, dual = price(a, k, unit, observe)
    offline = certificates(a, k, t, unit)
    for r in (repaired, joint, priced):
        assert r.ids == ref.ids and r.quotes == ref.quotes
        assert len(r.calls) == len(set(r.calls))
        assert certifies(a, k, t, set(r.calls))
    for subset in ("seq", "joint"):
        assert certifies(a, k, t, offline[subset])
    opt = len(offline["joint"])
    assert dual <= opt <= min(len(r.calls) for r in (repaired, joint, priced))
    return joint, (len(cap.calls), len(ref.ids - cap.ids), len(repaired.calls),
                   len(joint.calls), len(priced.calls), len(offline["seq"]), opt)


def breakdown(policy, data, factor, output):
    """Each required line enters exactly one of the first four categories."""
    absent = barred = low = cited = eligible_again = cited_again = extra = missing = 0
    threshold = policy["threshold"]
    for i in output.ids:
        row, scores = policy["rows"][i], data[i]
        pos = {line: j for j, line in enumerate(row["lines"])}
        required = set(scores["required"])
        emitted = {row["lines"][j] for j in output.quotes[i]}
        extra += len(emitted - required)
        missing += bool(required - emitted)
        for line in required:
            if line not in pos:
                absent += 1
                continue
            j = pos[line]
            u = row["caps"][j]
            if u < threshold * factor:
                barred += 1
                continue
            eligible_again += u < threshold
            if line in emitted:
                cited += 1
                cited_again += u < threshold
            else:
                low += 1
    return absent, barred, low, cited, eligible_again, cited_again, extra, missing


def run(all_quotas=False):
    if not __debug__:
        raise RuntimeError("Enable Python assertions to run the checks")
    print("Partial log:", check.run())
    policy, data = load("policy.json"), load("scores.json")
    assert len(data) == len(policy["rows"]) == 135
    assert sum(len(r["caps"]) for r in policy["rows"]) == 1883
    assert sum(len(r["required"]) for r in data) == 90
    print("engine factor k Cap displaced Repair Joint Price Seq Opt")
    quality = []
    for engine, factor in [("ce", 1), ("lm", 1), ("lm", .5)]:
        requests, values = pointwise(policy, data, engine, factor)
        quotas = range(1, 136) if all_quotas and factor == 1 else EXPECTED[engine]
        for k in quotas:
            result, costs = run_policy(requests, values, k)
            if factor == 1 and k in EXPECTED[engine]:
                assert costs == EXPECTED[engine][k]
            if engine == "lm" and k == 108:
                if factor == 1:
                    records = {(i, j): t for i, j, t in load("log.json")}
                    assert {(i, j): values[i][j] for i, j in result.calls} == records
                else:
                    assert costs[3] == 790
            if engine == "lm" and k in (108, 135):
                stats = breakdown(policy, data, factor, result)
                quality.append((factor, k, *stats))
            print(engine, factor, k, *costs)
    print("LM factor k absent barred below_score cited newly_eligible newly_cited extra incomplete")
    for row in quality:
        print("lm", *row)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", help="Replay every integer quota")
    run(parser.parse_args().all)
