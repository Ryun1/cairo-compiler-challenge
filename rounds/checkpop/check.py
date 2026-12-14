"""Release, closed proof and bytecode checks for same-source immutable pop guards."""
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
PINS=dict(A='a618defeea0633368b040768d6aa78e107de6df8',B='0032aa180593485bf2eb0c9581099c12a834864f')


def sources():
    names=('check.py','replay.py','Guard.lean','Pop.lean','../unitclip/Clip.lean','../unitclip/inspect_code.py',
           '../windows/review.py','../windows/source-pins.json','../readtail/results.json','../unitclip/results.json',
           '../readtail/core.json','../readtail/language.json')
    return {name:digest(HERE/name) for name in names} | benchmark.sources()


def load(name):
    return json.loads((HERE/(name+'.json')).read_text())


def shape(text):
    calls=('array_snapshot_pop_front','array_snapshot_pop_back')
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
            'front_1','back_1','front_2','back_2']
        assert re.findall(r'^trial::trial::(\w+)@F\d+\(',trial['named'],re.M)==[
            'first','last','next','different','updated']
        for name,row in items.items():
            original=rows['A']['artifacts'][name]
            assert set(row['rollback'])==set(benchmark.DENY)
            assert row['rollback']['both']==original['rollback']['both']
            replay.verify(row)
            with patch.object(base.validate,'verify',replay.verify):
                count=base.mutations(row)
            assert row['rollback']['both']==sha256(original['named'].encode()).hexdigest()
            assert row['rollback']['array_snapshot_pop_front']==row['rollback']['both']
            assert len(set(row['rollback'].values()))==(1 if k=='A' else 2)
            print(k,name,len(row['words']),count)
            counts.append((len(row['words']),count))
        front,back=((2,0),(1,1)) if k=='A' else ((1,0),(0,1))
        assert shape(frames['named'])==[front,back]*2+[(0,0)]*(2 if k=='A' else 0)
        assert shape(trial['named'])==[front,back,front]+[(2,0)]*2+[(0,0)]*(3 if k=='A' else 2)
        blocks=replay.verify(trial)
        prev=replay.verify(rows['A']['artifacts']['trial'])
        assert blocks[3:5]==prev[3:5] and blocks[-1]==prev[-1]
        assert blocks[5][:3]==prev[5][:3] and blocks[5][4:]==prev[5][4:]
        assert blocks[5][3]+trial['entries'][5]+2==trial['entries'][-1]
        assert blocks[5][1]==int.from_bytes(b'Index out of bounds','big')
    assert counts==[(206,207),(206,207),(114,114),(145,146)]
    assert replay.prove(rows)==50


def suite(data):
    from measure import verify
    language=load('language')
    core=load('core')
    assert data['revisions']==language['revisions']==core['revisions']
    assert language['source']==sha256(base.broad.examples.source().encode()).hexdigest()
    assert language['application'] and len(language['samples'][0]['vm'])==146
    assert core['baseline']==load('../readtail/core')['baseline']
    assert language['samples'][0]['vm']==load('../readtail/language')['samples'][1]['vm']
    assert not verify(language)
    assert not base.broad.core.review(core)


def focused(data,rebuild):
    assert {k:v['commit'] for k,v in data['revisions'].items()}==PINS
    assert data['sources']==benchmark.sources()
    assert data['order']==ORDER
    old=load('../readtail/results')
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
    assert selectors(a)==selectors(b) and len(selectors(a)['EXTERNAL'])==4
    assert a['compiled_hash']!=b['compiled_hash']
    sizes=[(c['sierra'],c['bytecode']) for c in (a,b)]
    print('class',sizes)
    observations=list(score.diff(rows['A']['vm'],rows['B']['vm']))
    rc='builtin.range_check_builtin'
    assert sizes==[(727,1342),(683,1237)]
    assert base.stats(observations)=={('gas','lower'):62,('steps','lower'):58,('holes','lower'):51}
    a,b=(rows[k]['vm'] for k in 'AB')
    for n,x in a.items():
        y=b[n]
        if n.startswith('guards::') and n.split('::')[-1] in (
                'advanced','live_result','later','reset','separate','separate_empty'):
            assert x==y
        if n.startswith('matrix::'):
            assert x['gas']>y['gas'] and x['holes']>y['holes']
            assert n.endswith('_0') or x['steps']>y['steps']
        if n.endswith('::totals'):
            assert x==load('../unitclip/results')['samples']['B']['vm'][n]
            assert x['steps']-y['steps']==2048 and x['gas']-y['gas']==204800
        assert x.get(rc,0)==y.get(rc,0)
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
