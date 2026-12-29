"""Recompute costs and paired counts from anonymized aggregate frequency tables."""
from pathlib import Path
import csv

def rows(stem):
    with Path(__file__).with_name(stem+'.csv').open(encoding='utf-8') as f:
        for row in csv.DictReader(f):
            yield {k:int(v) if v.isdecimal() else v for k,v in row.items()}

def run():
    pairs=list(rows('pairs'))
    total=sum(r['frequency'] for r in pairs)
    assert total==656
    counts=[sum(r['frequency'] for r in pairs if not r[field])
            for field in ['n_common','share_standard','share_area']]
    assert counts==[115,81,55]
    print('Repeated grade',total,'disjoint at item, standard, area',counts)
    au=list(rows('assessments'))
    below=sum(r['frequency'] for r in au if r['n_failed'])
    passed=sum(r['frequency'] for r in au if not r['n_failed'])
    assert (below,passed)==(1237,15620)
    assert sum(r['frequency']*r['early_order'] for r in au)==628735
    uk=list(rows('hygiene'))
    u=sum(r['below'] for r in uk)
    assert len(uk)==33 and sum(r['complete'] for r in uk)==45861 and u==917
    assert sum(r['mismatch'] for r in uk)==0
    events=list(rows('finals'))
    strict=[r for r in events if r['strict']]
    advancing=sum(r['advance'] for r in strict)
    other=sum(r['n']-r['advance'] for r in strict)
    assert (len(events),len(strict),advancing,other)==(48,47,400,163)
    print('ID, Group (if used), Item on the affected side, then unchanged checks on the other side')
    print('Childcare',below,below*7,below*40,passed*40)
    print('Food hygiene',u,'-',u*3,(45861-u)*3)
    print('Athletics',advancing,'-',advancing*3,other*3)

if __name__=='__main__':
    run()
