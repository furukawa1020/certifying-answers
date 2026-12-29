"""Check two private files and their common public records. Run with assertions."""
from pathlib import Path
from audit import Audit,read

here=Path(__file__).resolve().parent
policy=read(here/'policy.json')
for level,n in [('candidate',2), ('source',3), ('item',4)]:
    auditor=Audit(policy,level)
    assert auditor.cost==n
    identities=[]
    for path in ['scores.json','alternate.json']:
        holder=Audit(policy,level)
        checks=holder.offer(read(here/path))
        assert auditor.verify(auditor.log,checks)
        assert len(checks)==n
        identities.append([c['item'] for c in checks])
        for fields,values in [(auditor.log[:-1],checks),(auditor.log,checks[:-1])]:
            try:
                auditor.verify(fields,values)
            except ValueError:
                continue
            raise AssertionError("An incomplete list or offer was accepted.")
    if level=='source':
        assert identities==[['A1','B1','B3'],['A1','B2','B3']]
    print(level,n,auditor.log)
