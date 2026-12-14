"""Check the straight-line and guarded stages independently against their predecessors."""
from collections import Counter
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

import score
from score import HERE, WORK, TREES, ORDER, MODES, broad, checksum, digest, diff
import record
import validate

PINS = dict(A='983dbfadb7f4f017b8baac9da60b152d067bf3ee',
            B='b19f72e5ec15a79628d860a78d602dd225be31c7', C='01d86e41631fd84b0e7dfb0c41f13f5385eef18a')
BASE = dict(keys=5,mixed_credit=1024,one=1,repeated_points=1024,unique_points=128,
            boxed=1,chain=3,partial_write=3)


GUARDED = dict(baskets=1120, mixed_credit=1024, one=1, overflow=2, repeated_credit=1024,
               unique_credit=128, overdraft=1, partial_write=3, trim_endpoints=2)


def sources():
    files=('review.py','record.py','validate.py','Entries.lean','Replay.lean','trial.cairo',
           'views.cairo','../identity/program.rs','../identity/assemble.rs','../identity/emit.py',
           '../identity/views_check.py','../runtime128/wrapper.py','../translation/capture.py',
           '../translation/assembly.py','../identity/core.json','../identity/language.json')
    return {n:digest(HERE/n) for n in files} | score.sources()


def load(key):
    return json.loads((HERE/(key+'.json')).read_text())


def stats(old,new):
    changes=list(diff(old,new))
    print(dict(sorted(Counter((k,'lower' if y<x else 'higher') for _,k,x,y in changes).items())))
    for row in changes:
        n,k,x,y=row
        if k=='steps' or y>x:
            print(n,k,x,y)
    return changes


def observations(data):
    assert data['sources']==score.sources() and data['order']==ORDER
    assert {k:v['commit'] for k,v in data['revisions'].items()}==PINS
    arms=data['samples']
    assert set(arms)==set(data['controls'])==set(TREES)
    seen=set()
    for k,h in zip(ORDER,data['hashes'],strict=True):
        modes=MODES if k not in seen else ('default','on')
        assert h=={m:checksum(arms[k][m]) for m in modes}
        seen.add(k)
    base=arms['A']['default']
    assert base==arms['A']['on']
    assert arms['A']['ungassed']==arms['A']['ungassed-on']
    classes=[]
    for k,rows in arms.items():
        assert set(rows)==set(MODES)
        assert rows['default']==base and rows['ungassed']==arms['A']['ungassed']
        assert rows['off']==rows['rollback']=={n:base[n] for n in ('vm','statements')}
        controls=data['controls'][k]
        assert controls['meter-default']==controls['meter-off']==controls['meter-rollback']
        for mode in MODES:
            vm=rows[mode]['vm']
            gas=not mode.startswith('ungassed')
            assert len(vm)==(32 if gas else 23)
            assert all(('gas' in v)==gas and ('refund' in v)!=gas for v in vm.values())
            if gas:
                for name,v in vm.items():
                    if name.startswith('settlement::'):
                        assert v['syscall.LibraryCall']==(2 if name.endswith(('::one','::empty')) else 1)
            if mode in ('default','ungassed'):
                for fixture in rows[mode]['statements']:
                    part={n:v for n,v in vm.items() if n.startswith(fixture+'::')}
                    assert len(part)==dict(balances=10,guards=13,settlement=9)[fixture]
                    assert checksum(part)==controls[f'{mode}-{fixture}']
            msg=controls['meter-'+mode]
            if k!='A' and mode.endswith('on'):
                assert msg.count(' ... fail')==3, msg
                assert all(t+' refund' in msg for t in ('direct','callee','composed'))
            else:
                assert checksum(score.counters(msg,3,gas,True))==controls[
                    'default-gas' if gas else 'ungassed-gas']
        c=rows['on']['class']
        classes.append(c)
        assert c['unsupported'] is None
        assert c['abi']==base['class']['abi'] and c['abi']
        def selectors(c):
            return {name:[e['selector'] for e in entries] for name,entries in c['entries'].items()}
        assert selectors(c)==selectors(base['class']) and len(selectors(c)['EXTERNAL'])==4
    assert len({c['compiled_hash'] for c in classes})==3
    sizes=[(c['sierra'],c['bytecode']) for c in classes]
    print('class',sizes)
    assert sizes==[(1668,3803),(1665,3798),(1661,3795)]
    for k,prev,steps,ungassed,gas in [('B','A',13,8,13),('C','B',14,9,15),('C','A',22,14,23)]:
        for mode in ('on','ungassed-on'):
            before,after=[arms[t][mode]['vm'] for t in (prev,k)]
            print(prev,k,mode)
            changes=stats(before,after)
            count=steps if mode=='on' else ungassed
            counts=dict(steps=count, **{'builtin.range_check_builtin':count})
            counts.update(dict(gas=gas) if mode=='on' else dict(refund=count))
            assert all(y<x for _,key,x,y in changes)
            assert Counter(key for _,key,x,y in changes)==counts
            if mode=='ungassed-on':
                eliminated={n.split('::')[-1]:(x-y)//4050 for n,key,x,y in changes if key=='refund'}
                print('eliminated',eliminated)
                assert all((x-y)%4050==0 and x>y for _,key,x,y in changes if key=='refund')
                expected=BASE if k=='B' else GUARDED if prev=='B' else Counter(BASE)+Counter(GUARDED)
                assert eliminated==expected


def shape(source):
    return [(body.count('felt252_dict_entry_get<'),body.count('felt252_dict_entry_finalize<'))
            for body in re.split(r'^F\d+:$',source,flags=re.M)[1:]]


def mutations(program):
    checked=0
    for i in range(len(program['words'])):
        words=program['words'].copy()
        words[i]^=1
        try:
            validate.verify(dict(program,words=words))
        except AssertionError:
            checked+=1
        else:
            raise AssertionError('changed word accepted')
    hints=program['hints']
    for m in re.finditer(r'\(\d+, \[Core',hints):
        i=m.end()-1
        try:
            validate.verify(dict(program,hints=hints[:i]+'X'+hints[i+1:]))
        except AssertionError:
            checked+=1
        else:
            raise AssertionError('changed hint accepted')
    return checked


def artifacts(data,rebuild):
    arms={k:load('emitted-'+k) for k in TREES}
    old=arms['A']
    assert old['artifacts']['views-default']==old['artifacts']['views-on']
    source=validate.verify(old['artifacts']['views-on'])
    for k,v in arms.items():
        assert v['revision']==data['revisions'][k]
        assert v['compiler']==data['drivers'][k]['classes']
        if rebuild:
            assert record.collect(WORK/'elisionrun'/TREES[k],k)==v
        for name,h in v['controls'].items():
            if not name.endswith('-on'):
                assert h==old['controls'][name]
            if name in v['artifacts']:
                item=v['artifacts'][name]
                assert score.sha256(item['named'].encode()).hexdigest()==h
                if not name.endswith('-on'):
                    assert item==old['artifacts'][name]
        views=v['artifacts']['views-on']
        trial=v['artifacts']['trial-on']
        initial=(2,2)
        fused=(1,1)
        guarded=(1,2)
        straight=initial if k=='A' else fused
        conditional=guarded if k=='C' else initial
        assert shape(views['named'])==[straight]*3+[conditional]*4
        assert shape(trial['named'])[:6]==[(0,0),conditional,straight,straight,straight,conditional]
        code=validate.verify(views)
        if k=='B':
            assert code[3:]==source[3:]
        if k=='C':
            assert code[:3]==validate.verify(arms['B']['artifacts']['views-on'])[:3]
        counts=len(views['words']),mutations(views)
        assert counts==dict(A=(134,164),B=(126,150),C=(122,142))[k]
        print(k,counts[0],'words',counts[1],'corruptions rejected')
    validate.prove(arms)


def suite(data):
    baseline=dict(core=load('../identity/core')['baseline'],language=load('../identity/language')['samples'][0]['vm'])
    seen={}
    for name in ('AB','BC'):
        d=load('suite-'+name)
        assert d['order']==name+name[::-1]
        assert d['source']==score.sha256(broad.examples.source().encode()).hexdigest()
        assert d['hashes']==[checksum(d['samples'][k]) for k in d['order']]
        for k in name:
            assert d['revisions'][k]==data['revisions'][k]
            assert d['drivers'][k]==data['drivers'][k]['libraries']
            rows=d['samples'][k]
            assert rows['default']==baseline
            assert rows==seen.setdefault(k,rows)
        for group in ('core','language'):
            a,b=[seen[k].get('on',seen[k]['default'])[group] for k in name]
            print(name,group)
            changes=stats(a,b)
            assert len(a)==len(b)==(738 if group=='core' else 146)
            if name=='AB' or group=='core':
                assert not changes
            else:
                assert {(n,key):x-y for n,key,x,y in changes}=={
                    (f'cases::cases::histogram_{count}',key):count*delta
                    for count in (8,32,96) for key,delta in (
                        ('steps',11),('gas',1170),('builtin.range_check_builtin',1))}


def rerun(data):
    for k,path in TREES.items():
        tree=WORK/'elisionrun'/path
        with TemporaryDirectory(dir=tree.parent) as tmp:
            folder=Path(tmp)/k
            handles=score.build(tree,folder,k)
            for name in ('libraries','classes'):
                assert handles[name]==data['drivers'][k][name]
            rows={m:score.execute(tree,folder,k,m) for m in MODES}
            assert rows==data['samples'][k]
            score.controls(tree,folder,k,rows)


if __name__=='__main__':
    assert __debug__ and load('source-pins')==sources()
    data=load('trials')
    observations(data)
    artifacts(data,'--rebuild' in sys.argv)
    suite(data)
    if '--focus' in sys.argv:
        rerun(data)
