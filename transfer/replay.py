"""Numerical replay of the SciFact transfer diagnostic, Python 3.12 standard library."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from methods import Request, Result, brute, lazy, price, cap_then_repair
from optimal import certifies, certificates
from scans import cas_mid, rowwise

K = 240
N = 300
TOTAL = 3106
TAU = 0.5
TABLE_SHA256 = "0d89071e1b216a3ce64df956291a3ce3956f508edd98904c94766bbd57eaaff7"
TRANSCRIPT_SHA256 = "0b99e75315c25417113cee19b343050935ad31e274d199f1eb489ef0f92cd2aa"


def interval(a, k, unit, seen, selected):
    """Bound the optimum using only selected IDs and the Joint observations."""
    def endpoint(easy):
        scores = []
        for i, r in enumerate(a):
            minimize = (i in selected) == easy
            scores.append([seen.get((i, j), 0.0 if minimize else cap)
                           for j, cap in enumerate(r.bounds)])
        return scores

    low, high = endpoint(True), endpoint(False)
    assert certifies(a, k, high, set(seen))
    assert selected == set(sorted(range(len(a)), key=lambda i: (max(high[i]), i))[:k])
    small = certificates(a, k, low, unit)['joint']
    large = certificates(a, k, high, unit)['joint']
    assert large <= seen.keys() and certifies(a, k, high, large)
    return len(small), len(large), large


def compact(obj):
    return json.dumps(obj, separators=(',', ':'))


def load():
    payload = (HERE / 'pairs.jsonl').read_bytes()
    assert hashlib.sha256(payload).hexdigest() == TABLE_SHA256
    triples = [json.loads(line) for line in payload.splitlines()]
    for idx, row in enumerate(triples):
        claim, doc, sent, gold, tokens, p = row
        assert gold in (0, 1) and 0 < tokens <= 384 and 0.0 <= p <= 1.0
        if idx:
            assert triples[idx - 1][:3] < row[:3]
    assert len(triples) == TOTAL
    assert sum(r[3] for r in triples) == 131
    groups = {}
    for idx, row in enumerate(triples):
        groups.setdefault(row[0], []).append(idx)
    assert len(groups) == N and list(groups) == sorted(groups)
    return triples, list(groups), list(groups.values())


def run():
    data, claim_ids, idxs = load()
    t = [[data[q][-1] for q in js] for js in idxs]
    a = [Request(1.0, (1.0,) * len(v), (TAU,) * len(v)) for v in t]
    unit = [[1] * len(v) for v in t]
    required = [{j for j, q in enumerate(js) if data[q][3]} for js in idxs]
    assert sum(map(bool, required)) == 64
    policies = {}

    def run_policy(name, fn):
        observed = {}

        def read(i, j):
            assert (i, j) not in observed
            observed[i, j] = t[i][j]
            return observed[i, j]

        result = fn(read)
        outputs = result if isinstance(result, tuple) else (result,)
        for output in outputs:
            assert output.calls == list(observed)
        if len(outputs) == 2:
            policies['Cap'], policies['Repair'] = outputs
        else:
            policies[name] = result

    run_policy('Full', lambda f: brute(a, K, f))
    run_policy('Cap/Repair', lambda f: cap_then_repair(a, K, f))
    run_policy('Joint', lambda f: lazy(a, K, f))
    run_policy('Price', lambda f: price(a, K, unit, f)[0])
    run_policy('CAS midpoint', lambda f: cas_mid(a, K, f))
    run_policy('Row', lambda f: rowwise(a, K, f))
    full = policies['Full']
    expected = sorted(range(N), key=lambda i: (max(t[i]), claim_ids[i]))[:K]
    assert full.ids == set(expected)
    citations = [{j for j, p in enumerate(row) if p >= TAU} for row in t]
    assert full.quotes == {i: citations[i] for i in expected}

    def recover(calls):
        # Derive selected claims and citations only from logged scores.
        known = [dict() for _ in a]
        for i, j in calls:
            known[i][j] = t[i][j]
        order = sorted(range(N), key=lambda i: (max(known[i].values(), default=0.0), claim_ids[i]))
        ids = set(order[:K])
        return Result(ids, {i: {j for j, v in known[i].items() if v >= TAU}
                            for i in ids}, calls)

    opt = certificates(a, K, t, unit)['joint']
    policies['Opt'] = recover(sorted(opt))
    joint = policies['Joint']
    log = {key: t[key[0]][key[1]] for key in joint.calls}
    lower, upper, sub = interval(a, K, unit, log, joint.ids)
    assert lower <= len(opt) <= upper == len(sub) <= len(log)
    assert set(sub).issubset(log) and certifies(a, K, t, sub)
    # Unit caps force every sentence of each selected claim into the certificate.
    # Every rejected claim also needs at least one disqualifying observation,
    # because each selected claim has a positive observed maximum.
    mandatory = sum(len(t[i]) for i in full.ids)
    assert min(max(v) for v in t) > 0 and len(opt) == mandatory + (N - K)

    def stats(indices):
        return {
            'claims': len(indices),
            'claims_with_annotated_contradiction': sum(bool(required[i]) for i in indices),
            'claims_missing_any_annotated_sentence': sum(bool(required[i] - citations[i]) for i in indices),
            'claims_missing_all_annotated_sentences': sum(bool(required[i]) and
                                                         required[i].isdisjoint(citations[i]) for i in indices),
            'annotated_sentences': sum(len(required[i]) for i in indices),
            'annotated_sentences_cited': sum(len(required[i] & citations[i]) for i in indices),
            'annotated_sentences_missed': sum(len(required[i] - citations[i]) for i in indices),
            'extra_sentences_cited': sum(len(citations[i] - required[i]) for i in indices),
            'sentences_cited': sum(len(citations[i]) for i in indices),
        }

    def index_list(calls):
        return [idxs[i][j] for i, j in calls]

    output = [[claim_ids[i], [idxs[i][j] for j in sorted(full.quotes[i])]] for i in sorted(full.ids)]
    transcript = {'output': output, 'joint_subcertificate': index_list(sorted(sub)), 'checks': {}}
    report = {
        'n': N, 'k': K, 'pairs': len(data), 'threshold': TAU,
        'output_sha256': hashlib.sha256(compact(output).encode()).hexdigest(),
        'joint_log': {'lower': lower, 'upper': upper, 'checks': len(joint.calls)},
        'selected_sentences': mandatory,
        'methods': {},
        'selected_diagnostics': stats(full.ids),
        'all_sentence_diagnostics': stats(range(N)),
    }
    for name, q in policies.items():
        calls = q.calls
        assert len(calls) == len(set(calls)) and certifies(a, K, t, set(calls))
        assert q == recover(calls)
        agrees = (q.ids, q.quotes) == (full.ids, full.quotes)
        assert agrees
        seq = index_list(calls)
        transcript['checks'][name] = seq
        report['methods'][name] = {
            'checks': len(seq),
            'tokens': sum(data[i][4] for i in seq),
            'matches_full': agrees,
        }
    return report, compact(transcript) + '\n'


if __name__ == '__main__':
    assert __debug__, "Run with assertions enabled"
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--transcript", action="store_true",
                     help="Print the exact numerical transcript instead of the report.")
    args = cli.parse_args()
    report, transcript = run()
    assert json.dumps(report, indent=2) + '\n' == (HERE / 'report.json').read_text()
    assert hashlib.sha256(transcript.encode()).hexdigest() == TRANSCRIPT_SHA256
    if args.transcript:
        print(transcript, end="")
    else:
        print(json.dumps(report, indent=2))
        print("Verified the full report, selected claims, citations and ordered checks.")
