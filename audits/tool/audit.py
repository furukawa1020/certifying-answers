"""Public planning, private evidence selection and independent interval checks."""
import argparse
from decimal import Decimal,InvalidOperation
from fractions import Fraction
import json
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from universal import Public,plan,checklist


def require(condition):
    if not condition:
        raise ValueError('Invalid input or insufficient evidence.')


def unique(fields):
    data=dict(fields)
    require(len(data)==len(fields))
    return data


def read(path):
    return json.loads(path.read_text(encoding='utf-8'),parse_float=Decimal,object_pairs_hook=unique)


def dump(data):
    return json.dumps(data,ensure_ascii=False,indent=2)+'\n'


def numeric(x):
    if type(x) is str:
        x=Decimal(x)
    require(type(x) is int or (type(x) is Decimal and x.is_finite()))
    return Fraction(x)


def name(x):
    require(type(x) is str and x.strip() and x.isprintable())
    return x


def shape(x,keys):
    require(type(x) is dict and set(x)==set(keys))


class Audit:
    def __init__(self,policy,level='mixed'):
        require(level in ('candidate','source','item','mixed'))
        self.level=level
        shape(policy,('k','selected','candidates'))
        rows,k,out=policy['candidates'],policy['k'],policy['selected']
        require(type(rows) is list and type(out) is dict)
        require(type(k) is int and 1<=k<=len(rows) and len(out)==k)
        self.ids,self.candidates,self.rows,self.item,self.index,self.sources=[],{},[],[],[],[]
        self.release={}
        for i,r in enumerate(rows):
            shape(r,('id','base','items'))
            cid=name(r['id'])
            require(cid not in self.candidates and type(r['items']) is list)
            self.ids.append(cid)
            self.candidates[cid]=i
            idx,groups,caps,thresholds={},[],[],[]
            for j,x in enumerate(r['items']):
                shape(x,('id','cap','threshold','source'))
                lab=name(x['id'])
                require(lab not in idx)
                idx[lab]=j
                groups.append(name(x['source']))
                caps.append(numeric(x['cap']))
                thresholds.append(numeric(x['threshold']))
                require(caps[-1]>=0 and thresholds[-1]>0)
            self.rows.append(Public(numeric(r['base']),tuple(caps),tuple(thresholds)))
            self.index.append(idx)
            self.item.append(list(idx))
            self.sources.append(groups)
            if cid in out:
                flags=out[cid]
                require(type(flags) is list)
                js={idx[name(lab)] for lab in flags}
                require(len(js)==len(flags))
                self.release[i]=js
        require(len(self.release)==k)
        self.positions=plan(self.rows,self.release)
        self.allowed=[set(row) for row in self.positions]
        self.groups=[([None]*len(row) if level=='candidate' else
                      self.item[i] if level=='item' else row)
                     for i,row in enumerate(self.sources)]
        self.log=self._public(self.positions)
        self.cost=sum(len(p) if i in self.release else len({self.groups[i][j] for j in p})
                      for i,p in enumerate(self.positions))

    def _public(self,positions):
        records=[]
        for i,items in enumerate(positions):
            seen=set()
            # plan() emits indices in original policy order.
            for j in items:
                g=self.groups[i][j]
                entry={'candidate':self.ids[i]}
                if self.level in ('mixed','source'):
                    entry['source']=self.sources[i][j]
                if self.level=='item' or (self.level=='mixed' and i in self.release):
                    entry['item']=self.item[i][j]
                elif g in seen:
                    continue
                seen.add(g)
                records.append(entry)
        return records

    def lookup(self,source):
        require(self.level in ("source","mixed"))
        return list(dict.fromkeys(x['candidate'] for x in self.log if x['source']==source))

    def offer(self,bank):
        # Only this method requires the owner's full table.
        shape(bank,self.ids)
        scores=[]
        for i,cid in enumerate(self.ids):
            shape(bank[cid],self.item[i])
            values=[numeric(bank[cid][item]) for item in self.item[i]]
            require(all(0<=v<=cap for v,cap in zip(values,self.rows[i].cap)))
            scores.append(values)
        picks=checklist(self.positions,self.release,scores,self.groups)
        evidence=[]
        for i,items in enumerate(picks):
            for j in items:
                cid,lab=self.ids[i],self.item[i][j]
                evidence.append(dict(candidate=cid,item=lab,score=str(bank[cid][lab])))
        self.verify(self.log,evidence)
        return evidence

    def verify(self,public,evidence):
        # The public policy and supplied checks are the only inputs.
        require(type(evidence) is list and len(evidence)==self.cost)
        require(public==self.log)
        observed=[{} for _ in self.ids]
        for entry in evidence:
            shape(entry,('candidate','item','score'))
            i=self.candidates[entry['candidate']]
            j=self.index[i][entry['item']]
            v=numeric(entry['score'])
            require(j in self.allowed[i] and j not in observed[i] and 0<=v<=self.rows[i].cap[j])
            observed[i][j]=v
        # A rejected maximum might occur later than the source's first
        # pivotal position. Canonical order is public, not offer order.
        for i,row in enumerate(observed):
            if i in self.release:
                require(set(row)==self.allowed[i])
            else:
                sources={self.groups[i][j] for j in row}
                require(len(sources)==len(row))
                require(sources=={self.groups[i][j] for j in self.allowed[i]})
        lower,upper=[],[]
        for i,r in enumerate(self.rows):
            seen=observed[i]
            if i in self.release:
                require(all(j in seen or u<r.th[j] for j,u in enumerate(r.cap)))
                require({j for j,v in seen.items() if v>=r.th[j]}==self.release[i])
                worst=max((seen.get(j,u) for j,u in enumerate(r.cap)),default=0)
                lower.append((r.base-worst,-i))
            else:
                upper.append((r.base-max(seen.values(),default=0),-i))
        require(not upper or min(lower)>max(upper))
        return True


def main():
    parser=argparse.ArgumentParser(description='Plan from a public output or check private evidence.')
    sub=parser.add_subparsers(dest='action',required=True)
    cmds={s:sub.add_parser(s) for s in ['plan','lookup','offer','verify','costs']}
    for cmd in cmds.values():
        cmd.add_argument('policy',type=Path)
    for act in ('plan','offer','verify'):
        cmds[act].add_argument('--level',choices=('candidate','source','item','mixed'),default='mixed')
    cmds['lookup'].add_argument('source')
    cmds['offer'].add_argument('scores',type=Path)
    cmds['offer'].add_argument('--out',type=Path,required=True)
    cmds['verify'].add_argument('public',type=Path)
    cmds['verify'].add_argument('checks',type=Path)
    args=parser.parse_args()
    try:
        policy=read(args.policy)
        if args.action=='costs':
            sys.stdout.write(dump({level:Audit(policy,level).cost for level in ('candidate','source','item')}))
            return
        a=Audit(policy,getattr(args,'level','mixed'))
        if args.action=='plan':
            sys.stdout.write(dump(a.log))
        elif args.action=='lookup':
            sys.stdout.write(dump(a.lookup(args.source)))
        elif args.action=='offer':
            data=dump(a.offer(read(args.scores)))
            with open(args.out,'x',encoding='utf-8',opener=lambda p,f:os.open(p,f,0o600)) as f:
                f.write(data)
        else:
            a.verify(read(args.public),read(args.checks))
            print('PASS')
    except FileExistsError:
        parser.error('Choose a new file for private evidence.')
    except (ValueError,TypeError,KeyError,InvalidOperation,OSError,AssertionError):
        parser.error('Input inaccessible, invalid or insufficient to certify the result.')


if __name__=='__main__':
    main()
