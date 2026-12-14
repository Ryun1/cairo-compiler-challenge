"""Cross-check independent typed output, closed CASM replay and release counters."""
from collections import Counter
import json
import re
import sys
from tempfile import TemporaryDirectory

import score
from score import HERE, WORK, ORDER, checksum, deployed, digest, diff, matrix, sha256
import capture_windows as capture
import validate
import broad

PIN=dict(A='983dbfadb7f4f017b8baac9da60b152d067bf3ee',B='f714c16661c61e02f63b6b7bb16c77a90333f776')
TREES=dict(A='frameproof',B='windows')


def sources():
    paths=('review.py','validate.py','capture_windows.py','Window.lean','Replay.lean','Bridge.lean',
           'trial.cairo','../identity/emit.py','../identity/assemble.rs','../identity/program.rs',
           '../identity/views_check.py','../identity/broad.py','../dynamic/certificate.py',
           '../dynamic/paths.py','../runtime128/wrapper.py','../translation/assembly.py',
           '../translation/capture.py','../flow/core.py','../language/examples.py',
           '../identity/language.json','../identity/core.json')
    return {n:digest(HERE/n) for n in paths} | score.sources()


def load(name):
    return json.loads((HERE/(name+'.json')).read_text())


def shape(text):
    calls=('array_snapshot_multi_pop_front','array_snapshot_pop_front','array_get','unbox',
           'struct_deconstruct','box_forward_snapshot')
    return [tuple(len(re.findall(r'^'+op+'[<(]',body,re.M)) for op in calls)
            for body in re.split(r'^F\d+:$',text,flags=re.M)[1:]]


def mutations(row):
    count=0
    for i in range(len(row['words'])):
        words=row['words'].copy()
        words[i]^=1
        try:
            validate.verify(dict(row,words=words))
        except AssertionError:
            count+=1
        else:
            raise AssertionError(f'word corruption accepted at {i}')
    hints=row['hints']
    for m in re.finditer(r'\(\d+, \[Core',hints):
        i=m.end()-1
        try:
            validate.verify(dict(row,hints=hints[:i]+'X'+hints[i+1:]))
        except AssertionError:
            count+=1
        else:
            raise AssertionError('hint corruption accepted')
    return count


def artifacts(data,rebuild):
    arms={k:load('emitted-'+k) for k in 'AB'}
    counters=[]
    for arm,record in arms.items():
        assert record['revision']==data['revisions'][arm]
        assert record['libraries']==data['drivers'][arm]
        if rebuild:
            assert record==capture.collect(WORK/'elisionrun'/TREES[arm])
        entries=record['artifacts']
        frames=entries['frames']
        trial=entries['trial']
        assert frames['source']==sha256(matrix.frames().encode()).hexdigest()
        assert trial['source']==digest(HERE/'trial.cairo')
        assert re.findall(r'^frames::frames::(\w+)@F\d+\(',frames['named'],re.M)==[
            f'read_{n}_{size}' for n,size in validate.SHAPES]
        assert re.findall(r'^trial::trial::(\w+)@F\d+\(',trial['named'],re.M)==[
            'array_at','array_get','array_pop','array_multi']
        for name,row in entries.items():
            old=arms['A']['artifacts'][name]
            assert row['rollback']=={k:sha256(old['named'].encode()).hexdigest() for k in capture.ALLOW}
            validate.verify(row)
            count=mutations(row)
            print(arm,name,len(row['words']),count)
            counters.append((len(row['words']),count))
        at=lambda n: (0,1,n-1,n,1,0) if arm=='A' else (1,0,0,1,2,1)
        assert shape(frames['named'])==[at(n) for n,_ in validate.SHAPES]
        assert shape(trial['named'])==[at(4),at(4),(0,4,0,4,1,0),(1,0,0,1,2,0)]+[(0,)*6]*2
        blocks=validate.verify(trial)
        assert blocks[1]==validate.verify(frames)[1]
        if arm=='B':
            assert blocks[1]==blocks[3]
            base=validate.verify(arms['A']['artifacts']['trial'])
            assert blocks[2:]==base[2:]
    assert counters==[(439,454),(282,290),(157,161),(175,179)]
    validate.prove(arms)


def suite(data):
    from measure import verify
    base=load('language')
    core=load('core')
    assert data['revisions']==base['revisions']==core['revisions']
    assert base['source']==sha256(broad.examples.source().encode()).hexdigest()
    assert base['application'] and len(base['samples'][0]['vm'])==146
    assert core['baseline']==load('../identity/core')['baseline']
    assert base['samples'][0]['vm']==load('../identity/language')['samples'][0]['vm']
    assert not verify(base)
    assert not broad.core.review(core)


def stats(observations):
    return Counter((key,'higher' if y>x else 'lower') for n,key,x,y in observations)


def focused(data,rebuild):
    assert data['order']==ORDER
    assert data['sources']==score.sources()
    assert {k:v['commit'] for k,v in data['revisions'].items()}==PIN
    rows=data['samples']
    assert data['hashes']==[checksum(rows[k]) for k in ORDER]
    for k,sample in rows.items():
        if rebuild:
            tree=WORK/'elisionrun'/TREES[k]
            with TemporaryDirectory(dir=tree.parent) as tmp:
                folder=score.Path(tmp)
                score.prepare(folder)
                assert deployed.link(tree,folder/k)==data['drivers'][k]
                assert sample==score.sample(tree,folder,k)
        vm=sample['vm']
        assert Counter(n.split('::')[0] for n in vm)==score.COUNT
        assert all('gas' in v for v in vm.values())
    a,b=[rows[k]['contract'] for k in 'AB']
    assert a['abi']==b['abi'] and a['abi']
    assert a['unsupported'] is b['unsupported'] is None
    def selectors(c):
        return {k:[x['selector'] for x in rows] for k,rows in c['entries'].items()}
    assert selectors(a)==selectors(b) and len(selectors(a)['EXTERNAL'])==3
    assert a['compiled_hash']!=b['compiled_hash']
    sizes=[(c['sierra'],c['bytecode']) for c in (a,b)]
    print('class',sizes)
    observations=list(diff(rows['A']['vm'],rows['B']['vm']))
    print(stats(observations))
    assert sizes==[(765,1662),(687,1396)]
    rc='builtin.range_check_builtin'
    assert stats(observations)=={('steps','lower'):48,('gas','lower'):59,(rc,'lower'):48,
                                  ('steps','higher'):11,(rc,'higher'):11,
                                  ('holes','lower'):26,('holes','higher'):4}
    holes={n:(x,y) for n,key,x,y in observations if y>x and key=='holes'}
    assert holes=={'feed::tests::outgoing_records':(260,2052),
                   'reader::reader::outgoing_records':(259,2051),
                   'reader::reader::first':(3,10),'guards::guards::three_pairs':(7,9)}
    for item in rows.values():
        for name,counters in item['vm'].items():
            if name.startswith('feed::'):
                assert counters['syscall.LibraryCall']==1
    for n,key,x,y in observations:
        if key!='holes' and y>x:
            assert key in ('steps',rc) and y==x+1 and '::empty' in n
    for n,w in matrix.CASES:
        for label,length in matrix.checks(n):
            name=f'matrix::matrix::{label}_{n}_{w}'
            before,after=[rows[k]['vm'][name] for k in 'AB']
            if not (3 <= n <= 16 and n*w <= 64):
                assert before==after
                continue
            assert after['gas']<before['gas']
            assert after[rc]-before[rc]==(1 if length==0 else 2-n)
            assert (after['steps']<before['steps'])==(length!=0)
    for n,key,x,y in observations:
        if y>x or key=='steps':
            print(n,key,x,y)


if __name__=='__main__':
    assert __debug__ and load('source-pins')==sources()
    data=load('results')
    focused(data,'--focus' in sys.argv)
    artifacts(data,'--rebuild' in sys.argv)
    suite(data)
