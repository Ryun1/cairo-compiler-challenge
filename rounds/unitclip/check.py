"""Release, closed proof and bytecode checks for unit trimming."""
import importlib.util
import json
import re
import sys
from unittest.mock import patch

import benchmark
from benchmark import HERE, COUNT, ORDER, TREES, clips, checksum, digest, score, sha256
import inspect_code

spec=importlib.util.spec_from_file_location('contiguous',score.HERE/'review.py')
base=importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
PINS=dict(A='6156236fce17573b19b92b2a6496ed9fb34ec122',B='ad4be781ec66670633363bd35f61200a09a2041c')


def sources():
    names=('check.py','inspect_code.py','Clip.lean','Image.lean',
           '../windows/review.py','../windows/source-pins.json','../projections/results.json',
           '../projections/core.json','../projections/language.json')
    return {name:digest(HERE/name) for name in names} | benchmark.sources()


def load(name):
    return json.loads((HERE/(name+'.json')).read_text())


def shape(text):
    calls=('array_snapshot_pop_front','array_snapshot_pop_back','array_len','array_slice',
           'bounded_int_trim_min','u32_overflowing_sub')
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
        assert frames['source']==sha256(clips.frames().encode()).hexdigest()
        assert trial['source']==digest(HERE/'trial.cairo')
        assert re.findall(r'^frames::frames::(\w+)@F\d+\(',frames['named'],re.M)==[
            'front_1','back_1','front_2','back_2']
        assert re.findall(r'^trial::trial::(\w+)@F\d+\(',trial['named'],re.M)==[
            'front','back','first','two','other']
        for name,row in items.items():
            original=rows['A']['artifacts'][name]
            assert set(row['rollback'])==set(benchmark.DENY)
            assert row['rollback']['both']==original['rollback']['both']
            inspect_code.verify(row)
            with patch.object(base.validate,'verify',inspect_code.verify):
                count=base.mutations(row)
            assert row['rollback']['both']==sha256(original['named'].encode()).hexdigest()
            assert len(set(row['rollback'].values()))==(1 if k=='A' else 3)
            print(k,name,len(row['words']),count)
            counts.append((len(row['words']),count))
        old=(0,0,1,1,1,0)
        first=(1,0,1,1,1,0)
        front=(1,0,0,0,0,0)
        back=(0,1,0,0,0,0)
        empty=(0,)*6
        assert shape(frames['named'])==([old]*4+[empty]*2 if k=='A' else [front,back]*2)
        assert shape(trial['named'])==([old,old,first] if k=='A' else [front,back,front])+[
            (0,0,1,1,0,1),old]+[empty]*3
        blocks=inspect_code.verify(trial)
        assert blocks[3:]==inspect_code.verify(rows['A']['artifacts']['trial'])[3:]
    assert counts==[(236,241),(282,289),(96,96),(194,198)]
    assert inspect_code.prove(rows)==49


def suite(data):
    from measure import verify
    language=load('language')
    core=load('core')
    assert data['revisions']==language['revisions']==core['revisions']
    assert language['source']==sha256(base.broad.examples.source().encode()).hexdigest()
    assert language['application'] and len(language['samples'][0]['vm'])==146
    assert core['baseline']==load('../projections/core')['baseline']
    assert language['samples'][0]['vm']==load('../projections/language')['samples'][1]['vm']
    assert not verify(language)
    assert not base.broad.core.review(core)


def focused(data,rebuild):
    assert {k:v['commit'] for k,v in data['revisions'].items()}==PINS
    assert data['sources']==benchmark.sources()
    assert data['order']==ORDER
    old=load('../projections/results')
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
    assert selectors(a)==selectors(b) and len(selectors(a)['EXTERNAL'])==5
    assert a['compiled_hash']!=b['compiled_hash']
    sizes=[(c['sierra'],c['bytecode']) for c in (a,b)]
    print('class',sizes)
    observations=list(score.diff(rows['A']['vm'],rows['B']['vm']))
    rc='builtin.range_check_builtin'
    assert sizes==[(878,1856),(802,1633)]
    assert base.stats(observations)=={('steps','lower'):56,('gas','lower'):59,
                                      ('holes','lower'):47,(rc,'lower'):49}
    for name,x in rows['A']['vm'].items():
        y=rows['B']['vm'][name]
        if name.startswith('guards::') and name.split('::')[-1] not in (
                'nested_span','optional_empty','shared'):
            assert x==y
        if name.startswith('matrix::'):
            length=int(name.split('_')[-1])
            assert x[rc]-y[rc]==int(length>0)
            assert x['gas']>y['gas'] and x['holes']>y['holes']
            assert length==0 or x['steps']>y['steps']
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
