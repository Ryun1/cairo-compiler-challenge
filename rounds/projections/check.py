"""Review the sparse extension relative to the immediately preceding compiler."""
import importlib.util
import json
import re
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import projection
from projection import HERE, WORK, COUNT, ORDER, TREES, cases, checksum, deployed, digest, score, sha256
import proof

spec=importlib.util.spec_from_file_location('contiguous',score.HERE/'review.py')
base=importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
PINS=dict(A=base.PIN['B'],B='6156236fce17573b19b92b2a6496ed9fb34ec122')


def sources():
    names=('check.py','proof.py','Projection.lean','Sparse.lean',
           '../windows/review.py','../windows/results.json','../windows/source-pins.json')
    return {name:digest(HERE/name) for name in names} | projection.sources()


def load(name):
    return json.loads((HERE/(name+'.json')).read_text())


def artifacts(data,rebuild):
    rows={k:load('emitted-'+k) for k in TREES}
    counts=[]
    for k,record in rows.items():
        assert record['revision']==data['revisions'][k]
        assert record['libraries']==data['drivers'][k]
        if rebuild:
            assert projection.emit(k)==record
        items=record['artifacts']
        trial,frames=items['trial'],items['frames']
        assert frames['source']==sha256(cases.frames().encode()).hexdigest()
        assert trial['source']==digest(HERE/'trial.cairo')
        assert re.findall(r'^frames::frames::(\w+)@F\d+\(',frames['named'],re.M)==[
            f'read_{name}' for name in cases.FRAMES]
        assert re.findall(r'^trial::trial::(\w+)@F\d+\(',trial['named'],re.M)==[
            'array_at','array_get','array_pop','contiguous']
        for name,row in items.items():
            original=rows['A']['artifacts'][name]
            assert row['rollback']==original['rollback']
            assert set(row['rollback'])==set(projection.capture.ALLOW)
            assert len(set(row['rollback'].values()))==1
            if name=='frames':
                assert set(row['rollback'].values())=={sha256(original['named'].encode()).hexdigest()}
            proof.verify(row)
            verify=proof.validate.verify
            with patch.object(base.validate,'verify',lambda obj:verify(obj,proof.LENGTHS)):
                count=base.mutations(row)
            print(k,name,len(row['words']),count)
            counts.append((len(row['words']),count))
        grouped=(1,0,0,1,2,1)
        def shape(name):
            fields,_=cases.CASES[name]
            n=len(fields)
            p=int(0 in fields)
            return (0,p,n-p,n,1,0) if k=='A' else grouped
        assert base.shape(frames['named'])==[shape(n) for n in cases.FRAMES]
        assert base.shape(trial['named'])==[shape('scatter')]*2+[(0,4,0,4,1,0),grouped]+[(0,)*6]*2
        blocks=proof.verify(trial)
        assert blocks[1]==proof.verify(frames)[0]
        if k=='B':
            offsets=[int(i) for i in re.findall(r'\[\[fp \+ -4\] \+ (\d+)\]',frames['casm'])]
            assert offsets==[i*w+j for tag in cases.FRAMES for fields,w in [cases.CASES[tag]]
                             for i in fields for j in range(w)]
            assert frames['casm'].count('[[')==len(offsets)+2*len(cases.FRAMES)
            assert blocks[2:]==proof.verify(rows['A']['artifacts']['trial'])[2:]
    assert counts==[(450,465),(302,312),(197,202),(175,179)]
    assert proof.prove(rows)==77


def suite(data):
    from measure import verify
    language=load('language')
    core=load('core')
    assert data['revisions']==language['revisions']==core['revisions']
    assert language['source']==sha256(base.broad.examples.source().encode()).hexdigest()
    assert language['application'] and len(language['samples'][0]['vm'])==146
    assert core['baseline']==base.load('core')['baseline']
    assert language['samples'][0]['vm']==base.load('language')['samples'][1]['vm']
    assert not verify(language)
    assert not base.broad.core.review(core)


def focused(data,rebuild):
    assert {k:v['commit'] for k,v in data['revisions'].items()}==PINS
    assert data['sources']==projection.sources()
    assert data['order']==ORDER
    old=base.load('results')
    assert old['revisions']['B']==data['revisions']['A']
    assert old['drivers']['B']==data['drivers']['A']
    rows=data['samples']
    assert data['hashes']==[checksum(rows[k]) for k in ORDER]
    for k,v in rows.items():
        if rebuild:
            tree=WORK/'elisionrun'/TREES[k]
            with TemporaryDirectory(dir=tree.parent) as tmp:
                folder=projection.Path(tmp)
                projection.prepare(folder)
                assert deployed.link(tree,folder/k)==data['drivers'][k]
                assert projection.sample(tree,folder,k)==v
        assert base.Counter(n.split('::')[0] for n in v['vm'])==COUNT
        for name,counters in v['vm'].items():
            assert 'gas' in counters
            if name.startswith('feed::'):
                assert counters['syscall.LibraryCall']==1
            if k=='A' and name.startswith('guards::'):
                assert counters==old['samples']['B']['vm'][name]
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
    print(base.stats(observations))
    assert sizes==[(739,1520),(703,1383)]
    rc='builtin.range_check_builtin'
    assert base.stats(observations)=={('gas','lower'):88,('steps','lower'):87,
        ('steps','higher'):1,(rc,'lower'):50,(rc,'higher'):1,('holes','lower'):56,
        ('holes','higher'):3}
    assert {(n,key):y-x for n,key,x,y in observations if y>x}=={
        ('feed::tests::outgoing_records','holes'):768,
        ('reader::reader::selected','holes'):768,
        ('guards::guards::discontinuous','holes'):3,
        ('matrix::matrix::zero_0',rc):1,
        ('matrix::matrix::zero_0','steps'):1}
    for tag,(indices,size) in cases.CASES.items():
        for length in cases.lengths(tag):
            name=f'matrix::matrix::{tag}_{length}'
            before,after=[rows[k]['vm'][name] for k in 'AB']
            if tag in ('single','double','contiguous','wide','beyond','repeat'):
                assert before==after
                continue
            reached=0
            for i in indices:
                reached+=int(i!=0)
                if i>=length:
                    break
            assert before[rc]-after[rc]==reached-1
            assert before['gas']>after['gas']
            assert (before['steps']>after['steps'])==(length>0 or indices[0]!=0)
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
