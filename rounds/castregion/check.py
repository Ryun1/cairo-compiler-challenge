"""Release, closed proof and bytecode checks for interleaved common-failure schema checks."""
import importlib.util
import json
import re
import sys
from unittest.mock import patch

import benchmark
from benchmark import HERE, COUNT, ORDER, TREES, cases, checksum, digest, score, sha256
import replay
import closed

spec=importlib.util.spec_from_file_location('contiguous',score.HERE/'review.py')
base=importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
PINS=dict(A='887a6b9a7754def709d4648ef0759691272f92bf',B='e7cdd95e74e0a938e307aa14aace31d69890d495')


def sources():
    names=('check.py','replay.py','closed.py','Region.lean','../castchain/Chain.lean',
           'rejected.json','rejected-pins.json','../castchain/image.py','../windows/review.py','../windows/source-pins.json',
           '../castchain/results.json','../castchain/core.json','../castchain/language.json')
    return {name:digest(HERE/name) for name in names} | benchmark.sources()


def load(name):
    return json.loads((HERE/(name+'.json')).read_text())


def shape(text):
    pattern=r'^([ui]\d+_try_from_felt252|upcast<[^>]+>|downcast<[^>]+>|u128s_from_felt252)\('
    return [re.findall(pattern,body,re.M) for body in re.split(r'^F\d+:$',text,flags=re.M)[1:]]


def expected(name,arm):
    def chain(src,mid,dst):
        if arm=='B':
            return [f'downcast<{src}, {dst}>']
        return ([f'{mid}_try_from_felt252'] if src=='felt252' else [f'downcast<{src}, {mid}>'])+[
            f'downcast<{mid}, {dst}>']
    if name in ('pair','last','live','classify'):
        if name=='classify':
            return ['downcast<u128, u64>']*2+['downcast<u64, u8>']
        if name=='live':
            return (['downcast<u128, u8>','downcast<u128, u32>','upcast<u8, u64>'] if arm=='B'
                    else ['downcast<u128, u64>']*2+['downcast<u64, u8>','downcast<u64, u32>'])
        rows=[chain('felt252','u64',t) for t in ('u8','u32')]
        return [x for cols in zip(*rows,strict=True) for x in cols]
    types=cases.CASES[name]
    if arm=='B':
        return [f'downcast<{types[0]}, {types[-1]}>']*2
    ops=[f'downcast<{u}, {v}>' if u!='felt252' else (
        'u128s_from_felt252' if v=='u128' else f'{v}_try_from_felt252')
        for u,v in zip(types,types[1:])]
    return [x for op in ops for x in (op,op)]


def artifacts(data,rebuild):
    rows={k:load('emitted-'+k) for k in TREES}
    counts=[]
    for k,record in rows.items():
        assert record['revision']==data['revisions'][k]
        assert record['libraries']==data['drivers'][k]
        if rebuild:
            assert benchmark.emit(k)==record
        items=record['artifacts']
        trial,frames=items['trial'],items['frames']
        assert frames['source']==sha256(cases.frames().encode()).hexdigest()
        assert trial['source']==digest(HERE/'trial.cairo')
        for name,row in items.items():
            original=rows['A']['artifacts'][name]
            assert set(row['rollback'])==set(benchmark.DENY)
            before=sha256(original['named'].encode()).hexdigest()
            after=sha256(row['named'].encode()).hexdigest()
            assert row['rollback']['both']==row['rollback']['downcast']==before
            if k=='B' and name=='trial':
                assert len(set(row['rollback'].values()))==4
                assert after not in row['rollback'].values()
            else:
                for op in set(benchmark.DENY)-{'both','downcast'}:
                    assert row['rollback'][op]==after
            with patch.object(base.validate,'verify',replay.verify):
                count=base.mutations(row)
            print(k,name,len(row['words']),count)
            counts.append((len(row['words']),count))
            spec=replay.TRIAL if name=='trial' else cases.FRAMES
            assert re.findall(rf'^{name}::{name}::(\w+)@F\d+\(',row['named'],re.M)==list(spec)
            assert shape(row['named'])==[expected(entry,k) for entry in spec],shape(row['named'])
            block=replay.verify(row)
            ref=replay.verify(original)
            for i,entry in enumerate(spec):
                assert (block[i]==ref[i])==(k=='A' or entry=='classify')
    assert counts==[(418,444),(401,420),(240,254),(309,322)]
    paths=replay.prove(rows)
    assert len(paths)==32
    for arm,n in (('A',[7,5,9,13,9,9,5,4]),('B',[5,3,5,5,7,7,3,4])):
        for mode in (True,False):
            observed=[paths[f'{arm}_{module}_{fn}_{mode}']
                      for module,spec in (('frames',cases.FRAMES),('trial',replay.TRIAL)) for fn in spec]
            assert observed==n
    closed.prove()


def suite(data):
    from measure import verify
    language=load('language')
    core=load('core')
    assert data['revisions']==language['revisions']==core['revisions']
    assert language['source']==sha256(base.broad.examples.source().encode()).hexdigest()
    assert language['application'] and len(language['samples'][0]['vm'])==146
    assert core['baseline']==load('../castchain/core')['baseline']
    assert language['samples'][0]['vm']==load('../castchain/language')['samples'][1]['vm']
    assert not verify(language)
    assert not base.broad.core.review(core)


def focused(data,rebuild):
    assert {k:v['commit'] for k,v in data['revisions'].items()}==PINS
    assert data['sources']==benchmark.sources()
    assert data['order']==ORDER
    old=load('../castchain/results')
    assert old['revisions']['B']==data['revisions']['A']
    assert old['drivers']['B']==data['drivers']['A']
    rows=data['samples']
    assert data['hashes']==[checksum(rows[k]) for k in ORDER]
    rejected=load('rejected')
    assert rejected['A']==rows['A']
    assert digest(HERE/'rejected.json')==load('rejected-pins')['rejected.json']
    excess=[(n,y-x) for n,f,x,y in score.diff(rejected['A']['vm'],rejected['B']['vm'])
            if f=='gas' and y>x]
    assert len(excess)==19 and all('::amounts_' in n and rise==170 for n,rise in excess)
    if rebuild:
        assert benchmark.run('pilot')==rows
    for k,v in rows.items():
        assert base.Counter(n.split('::')[0] for n in v['vm'])==COUNT
        for name,counters in v['vm'].items():
            assert 'gas' in counters
            if name.startswith('feed::'):
                assert counters['syscall.LibraryCall']==1
    a,b=[rows[k]['contract'] for k in 'AB']
    assert a['abi']==b['abi'] and a['abi']
    assert a['unsupported'] is b['unsupported'] is None
    def selectors(c):
        return {k:[x['selector'] for x in rows] for k,rows in c['entries'].items()}
    assert selectors(a)==selectors(b) and len(selectors(a)['EXTERNAL'])==3
    assert a['compiled_hash']!=b['compiled_hash']
    sizes=[(c['sierra'],c['bytecode']) for c in (a,b)]
    print('class',sizes)
    observations=list(score.diff(rows['A']['vm'],rows['B']['vm']))
    rc='builtin.range_check_builtin'
    assert sizes==[(739,1556),(723,1476)]
    assert base.stats(observations)=={
        ('gas','lower'):201,('steps','lower'):156,(rc,'lower'):137,('holes','lower'):65,
        ('holes','higher'):36,('steps','higher'):7,(rc,'higher'):5}
    a,b=(rows[k]['vm'] for k in 'AB')
    for n,x in a.items():
        y=b[n]
        tag=n.split('::')[-1]
        if n.startswith('guards::') and tag in ('consumed','distinct_panic','high_limb','no_panic','observed','priority'):
            assert x==y
        if n.startswith('matrix::'):
            name,index=tag.rsplit('_',1)
            value=cases.values(name)[int(index)]
            if name in closed.MISS or name=='amounts':
                assert x==y
            else:
                assert y['gas']<x['gas']
                if cases.outcome(name,value)!='None':
                    assert y['steps']<x['steps'] and y.get(rc,0)<=x.get(rc,0)
                if y['steps']>x['steps'] or y.get(rc,0)>x.get(rc,0):
                    assert name=='wire'
                    assert y['steps']<=x['steps']+2 and y[rc]<=x[rc]+1
        if tag=='totals':
            assert x['steps']-y['steps']==4096 and x[rc]-y[rc]==1536
            assert y['holes']-x['holes']==1536
        if tag=='billed':
            assert x['steps']-y['steps']==3078 and x[rc]-y[rc]==1026
            assert x['holes']==y['holes']
    for n,key,x,y in observations:
        if y>x or (key=='steps' and not n.startswith('matrix::')):
            print(n,key,x,y)


if __name__=='__main__':
    assert __debug__ and load('source-pins')==sources()
    assert base.load('source-pins')==base.sources()
    data=load('results')
    focused(data,'--focus' in sys.argv)
    artifacts(data,'--rebuild' in sys.argv)
    suite(data)
