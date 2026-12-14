"""Release, closed proof and bytecode checks for a projected record with tail forwarding."""
import importlib.util
import json
import re
import sys
from unittest.mock import patch

import benchmark
from benchmark import HERE, COUNT, ORDER, TREES, cases, checksum, digest, score, sha256
import replay

spec=importlib.util.spec_from_file_location('contiguous',score.HERE/'review.py')
base=importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
PINS=dict(A='ad4be781ec66670633363bd35f61200a09a2041c',B='a618defeea0633368b040768d6aa78e107de6df8')


def sources():
    names=('check.py','replay.py','Cursor.lean','Paths.lean','../unitclip/Clip.lean','../unitclip/inspect_code.py',
           '../projections/Projection.lean','../projections/Sparse.lean',
           '../windows/review.py','../windows/source-pins.json','../unitclip/results.json',
           '../unitclip/core.json','../unitclip/language.json')
    return {name:digest(HERE/name) for name in names} | benchmark.sources()


def load(name):
    return json.loads((HERE/(name+'.json')).read_text())


def shape(text):
    calls=('array_snapshot_pop_front','array_get','array_snapshot_multi_pop_front','array_len',
           'u32_overflowing_sub','array_slice')
    return [tuple(len(re.findall(r'^'+op+'[<(]',body,re.M)) for op in calls)
            for body in re.split(r'^F\d+:$',text,flags=re.M)[1:]]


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
        assert re.findall(r'^frames::frames::(\w+)@F\d+\(',frames['named'],re.M)==[
            'read_'+key for key in cases.FRAMES]
        assert re.findall(r'^trial::trial::(\w+)@F\d+\(',trial['named'],re.M)==[
            'all','opt','last','mixed','update']
        for name,row in items.items():
            original=rows['A']['artifacts'][name]
            assert row['rollback']=={d:sha256(original['named'].encode()).hexdigest()
                                     for d in benchmark.capture.ALLOW}
            replay.verify(row)
            with patch.object(base.validate,'verify',replay.verify):
                count=base.mutations(row)
            print(k,name,len(row['words']),count)
            counts.append((len(row['words']),count))
        z=(0,)*6
        def forms(calls,helpers=2):
            if k=='A':
                return [(p,g,0,1,1,1) for p,g in calls]+[z]*3
            return [(0,0,1,1,1,0)]*len(calls)+[z]*helpers
        assert shape(frames['named'])==forms([(0,2),(1,3),(0,3),(0,3)])
        assert shape(trial['named'])==forms([(1,2),(1,2),(0,1),(0,2),(1,2)],3)
        for name,row in items.items():
            expected=[8,8,16,64] if name=='frames' else [3,3,16,4,3]
            raw=[int(n) for n in re.findall(r'memory\[fp \+ -4\] \+ (\d+) <= memory\[fp \+ -3\]',row['casm'])]
            assert raw==(expected if k=='B' else [])
            assert row['casm'].count('< 4294967296 %}')==len(expected)
    assert counts==[(711,731),(614,634),(372,381),(359,370)]
    assert replay.prove(rows)==105


def suite(data):
    from measure import verify
    language=load('language')
    core=load('core')
    assert data['revisions']==language['revisions']==core['revisions']
    assert language['source']==sha256(base.broad.examples.source().encode()).hexdigest()
    assert language['application'] and len(language['samples'][0]['vm'])==146
    assert core['baseline']==load('../unitclip/core')['baseline']
    assert language['samples'][0]['vm']==load('../unitclip/language')['samples'][1]['vm']
    assert not verify(language)
    assert not base.broad.core.review(core)


def focused(data,rebuild):
    assert {k:v['commit'] for k,v in data['revisions'].items()}==PINS
    assert data['sources']==benchmark.sources()
    assert data['order']==ORDER
    old=load('../unitclip/results')
    assert old['revisions']['B']==data['revisions']['A']
    assert old['drivers']['B']==data['drivers']['A']
    rows=data['samples']
    assert data['hashes']==[checksum(rows[k]) for k in ORDER]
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
    assert sizes==[(755,1571),(707,1380)]
    assert base.stats(observations)=={('steps','lower'):99,('gas','lower'):101,
        ('holes','lower'):65,(rc,'lower'):59,('holes','higher'):36,(rc,'higher'):2,
        ('steps','higher'):2}
    assert {(n,key):y-x for n,key,x,y in observations if y>x and key!='holes'}=={
        (f'matrix::matrix::{key}_0',resource):delta for key in ('zero','contiguous')
        for resource,delta in [('steps',2),(rc,1)]}
    a,b=(rows[k]['vm'] for k in 'AB')
    for n,key,x,y in observations:
        if key=='holes' and y>x:
            assert y-x<=1280
            if n.startswith('matrix::'):
                assert y-x<=5
    for name,x in a.items():
        if name.startswith('guards::') and not name.endswith('::aliases'):
            assert x==b[name]
    for tag,(fields,w) in cases.CASES.items():
        for n in cases.lengths(tag):
            key=f'matrix::matrix::{tag}_{n}'
            x,y=a[key],b[key]
            if tag in ('single','wide','beyond','repeat'):
                assert x==y
                continue
            reached=0
            for index in fields:
                reached+=int(index!=0)
                if index>=n:
                    break
            assert x[rc]-y[rc]==reached-1+int(max(fields)<n)
            assert x['gas']>y['gas']
            assert (x['steps']>y['steps'])==(n>0 or fields[0]!=0)
    for n,key,x,y in observations:
        if y>x or key=='steps':
            print(n,key,x,y)


if __name__=='__main__':
    assert __debug__ and load('source-pins')==sources()
    assert base.load('source-pins')==base.sources()
    data=load('results')
    focused(data,'--focus' in sys.argv)
    artifacts(data,'--rebuild' in sys.argv)
    suite(data)
