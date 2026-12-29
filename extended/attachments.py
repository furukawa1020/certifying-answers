"""Post hoc attachment comparison for fixed 90%-target selections, no inference."""
from pathlib import Path
from collections import Counter
import csv
import io
import sys
from replay import frozen_inputs

HERE = Path(__file__).resolve().parent
RESULTS = HERE / 'results'

def controls():
    # Use the saved cutoffs. No calibration or threshold search in this analysis.
    with (RESULTS / 'calibration.csv').open() as src:
        cutoffs = {int(x['fold']): (float(x['a']), float(x['theta']))
                   for x in csv.DictReader(src)
                   if x['policy']=='screened' and x['target']=='90'}
    assert set(cutoffs)==set(range(4))
    _, tasks, g = frozen_inputs()
    records = []
    summed = {method: Counter() for method in ('attach_all_eligible','verified','no_citations')}
    for fold, (_, test, _) in enumerate(tasks):
        a, theta = cutoffs[fold]
        caps = {i: [h if h >= a else 0 for h in q['h']] for i,q in test.items()}
        scores = {i: [u*g[i,j] for j,u in enumerate(row)] for i,row in caps.items()}
        # Scores determine the common list of 223 replies per fold. Only the
        # attachment decision in the first control ignores the 7B multipliers.
        selected = sorted(test,key=lambda i:(max(scores[i])-test[i]['base'],i))[:223]
        stats = {m: Counter() for m in summed}
        for i in selected:
            row = test[i]
            gold = set(row['required'])
            eligible = {j for j,u in enumerate(caps[i]) if u>=theta}
            cited = {j for j,t in enumerate(scores[i]) if t>=theta}
            assert cited <= eligible
            for method, lines in [('attach_all_eligible',eligible),('verified',cited),('no_citations',set())]:
                stats[method].update(replies=1,required=len(gold),
                    retrieved=sum(j>=0 for j in gold),eligible=len(eligible),
                    attachments=len(lines),hits=len(gold & lines),extras=len(lines-gold),
                    missing_any=int(bool(gold-lines)),
                    strict=int(row['correct'] and gold==lines))
        for method, counts in stats.items():
            summed[method].update(counts)
            records.append(dict(fold=fold,method=method,**counts))
    for method, counts in summed.items():
        records.append(dict(fold='pooled',method=method,**counts))
    with (RESULTS / 'pooled.csv').open() as src:
        ref, = [r for r in csv.DictReader(src)
                if (r['policy'],r['target'],r['k'])==('screened','90','223')]
    for method, fields in {
        'attach_all_eligible': {'attachments':'mandatory','hits':'eligible'},
        'verified': {'hits':'hits','extras':'extra','strict':'strict','missing_any':'omitted'},
        'no_citations': {'strict':'no_citations'}}.items():
        for a,b in fields.items():
            assert summed[method][a]==int(ref[b])
    for r in records:
        n = r['attachments']
        r['precision'] = format(r['hits']/n,'.9f') if n else ''
        r['fraction_attached'] = format(n/r['eligible'],'.9f')
    return records

if __name__ == '__main__':
    assert __debug__ and sys.argv[1:] in ([], ['--write'])
    rows=controls()
    buff=io.StringIO()
    w=csv.DictWriter(buff,list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    out=RESULTS/'attachments.csv'
    if '--write' in sys.argv:
        out.write_bytes(buff.getvalue().encode())
    assert out.read_bytes()==buff.getvalue().encode()
    print(buff.getvalue(),end='')
