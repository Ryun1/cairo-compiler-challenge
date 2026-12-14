"""Compare the gas-disabled and metered opt-in results separately."""
from collections import Counter
import json
import re
import sys

import broad
import emit
import run
import views_check as vc
from run import HERE, WORK, MODES, ORDER, checksum, digest, diff

PINS = dict(A='983dbfadb7f4f017b8baac9da60b152d067bf3ee', B='3f1153add277e2e92c024165a0bb0dedfb8331bc')
ARMS = dict(A='frameproof',B='identity')
NAMES = ['copied','cloned','duplicate','observe','mutable','escaped','pushed']


def load(name):
    return json.loads((HERE/(name+'.json')).read_text())


def sources():
    names = ('review.py','views_check.py','Copy.lean','Layouts.lean','emit.py','broad.py',
             'views.cairo','trial.cairo','program.rs','assemble.rs','../dynamic/certificate.py',
             '../dynamic/paths.py','../translation/assembly.py','../translation/capture.py',
             '../runtime128/wrapper.py','../flow/core.py','../language/examples.py')
    return {name:digest(HERE/name) for name in names}


def stats(rows):
    return dict(Counter((field, 'lower' if y<x else 'higher') for _,field,x,y in rows))


def verify_samples(data):
    assert data['sources']==run.sources()
    assert data['order']==ORDER
    assert {k:v['commit'] for k,v in data['revisions'].items()}==PINS
    for i,(k,obs) in enumerate(zip(ORDER,data['hashes'],strict=True)):
        samples=data['samples'][k]
        modes=MODES if i in (0,5) else ('default','ungassed','on')
        assert obs=={name:checksum(samples[name]) for name in modes}
    a,b=[data['samples'][k] for k in 'AB']
    for mode in ('default','off','pair','quad','rollback'):
        assert a[mode]==b[mode]
    assert a['default']==a['on']
    for arm,rows in data['samples'].items():
        assert set(rows)==set(MODES)
        control=data['controls'][arm]
        for mode in MODES:
            n = 15 if mode=='ungassed' else 23
            vm=rows[mode]['vm']
            assert len(vm)==n
            assert all(('gas' in v)==(n==23) for v in vm.values())
            if n==23:
                for name,row in vm.items():
                    if name.startswith('broker::tests::'):
                        assert row['syscall.LibraryCall']==(2 if name.endswith(('::empty','::no_orders')) else 1)
            if mode in ('default','ungassed'):
                for fixture in rows[mode]['statements']:
                    part={k:v for k,v in vm.items() if k.startswith(fixture+'::')}
                    assert len(part)==dict(ledger=7,broker=8,guards=8)[fixture]
                    assert checksum(part)==control[f'{mode}-{fixture}']
        assert rows['default']['vm']==rows['off']['vm']==rows['rollback']['vm']
        assert control['meter-default']==control['meter-off']==control['meter-rollback']
        assert '3 passed; 0 failed;' in control['meter-default']
    assert data['controls']['A']['meter-default']==data['controls']['B']['meter-default']
    assert data['controls']['A']['meter-on']==data['controls']['A']['meter-default']
    negative=data['controls']['B']['meter-on']
    assert '::sees_charge ... fail' in negative and '::insufficient ... fail' in negative
    assert 'copy was not charged' in negative and '::explicit_charge ... ok' in negative
    before,after=a['default']['class'],b['on']['class']
    assert before['abi']==after['abi'] and before['abi']
    assert all(c['unsupported'] is None for c in (before,after))
    def selectors(c):
        return {k:[x['selector'] for x in rows] for k,rows in c['entries'].items()}
    assert selectors(before)==selectors(after) and len(selectors(before)['EXTERNAL'])==2
    assert before['compiled_hash']!=after['compiled_hash']
    sizes=[(c['sierra'],c['bytecode']) for c in (before,after)]
    assert sizes==[(817,1398),(747,1244)]
    print('class',sizes)
    for mode in ('ungassed','on'):
        old,new=a[mode]['vm'],b[mode]['vm']
        changes=list(diff(old,new))
        expected={('steps','lower'):8,('holes','lower'):6} if mode=='ungassed' else {
            ('steps','lower'):16,('gas','lower'):16,('holes','lower'):10,
            ('builtin.range_check_builtin','lower'):16,('holes','higher'):1}
        assert stats(changes)==expected
        assert [(name,field,x,y) for name,field,x,y in changes if y>x]==(
            [] if mode=='ungassed' else [('broker::tests::no_orders','holes',16,18)])
        assert all(not name.startswith('guards::') or name.endswith('::multiple')
                   for name,_,_,_ in changes)
        print(mode,stats(changes))
        for name,field,x,y in changes:
            if field=='steps' or y>x:
                print(name,field,x,y)


def verify_artifacts(data, rebuild):
    rows={arm:load('emitted-'+arm) for arm in 'AB'}
    for arm,row in rows.items():
        assert row['revision']==data['revisions'][arm]
        assert row['compiler']==data['drivers'][arm]['classes']
        if rebuild:
            assert emit.collect(WORK/'elisionrun'/ARMS[arm],arm=='B')==row
        for n,entry in row['artifacts'].items():
            from hashlib import sha256
            assert sha256(entry['named'].encode()).hexdigest()==row['controls'][n]
    x,y=[rows[k]['controls'] for k in 'AB']
    for name in ('views','trial'):
        def key(mode):
            return name+'-'+mode
        for mode in (*MODES,'ungassed-rollback'):
            if mode not in ('on','ungassed'):
                assert x[key(mode)]==y[key(mode)]
        assert x[key('on')]==x[key('default')]==y[key('off')]==y[key('rollback')]
        assert x[key('ungassed')]==y[key('ungassed-rollback')]
    a,b=[rows[k]['artifacts'] for k in 'AB']
    for name in ('views','trial'):
        assert a[name+'-default']==a[name+'-on']==b[name+'-default']
    for mode in ('on','ungassed'):
        before,after=[vc.body(t['trial-'+mode]['named'],'trial',NAMES) for t in (a,b)]
        for n in ('mutable','escaped'):
            assert before[n]==after[n] and 'function_call' in after[n]
        for n in (*vc.NAMES,'observe'):
            assert before[n][:2]==['array_new','function_call'] and after[n]==before[n][2:]
    images=[('paidSource',True,True,a['views-default']),('freeSource',True,False,a['views-ungassed']),
            ('paidTarget',False,True,b['views-on']),('freeTarget',False,False,b['views-ungassed'])]
    vc.lean(images)
    rejected=sum(vc.mutations(r) for _,_,_,r in images)
    assert rejected==480
    print('corruptions rejected',rejected)


def verify_suite(data):
    base=load('language')
    suite=load('core')
    opt=load('opted-suite')
    from measure import verify
    from hashlib import sha256
    assert data['revisions']==base['revisions']==suite['revisions']==opt['revisions']
    assert base['application'] and len(base['samples'][0]['vm'])==146
    assert base['source']==opt['source']==sha256(broad.examples.source().encode()).hexdigest()
    assert not verify(base) and not broad.core.review(suite)
    assert suite['abba'][0]==json.loads((HERE.parent/'dynamic/field-core.json').read_text())['abba'][1]
    assert base['samples'][0]['vm']==json.loads((HERE.parent/'dynamic/field-language.json').read_text())['samples'][1]['vm']
    assert opt['order']=='ABBA'
    assert [checksum(opt['samples'][k]) for k in opt['order']]==opt['hashes']
    assert opt['libraries']=={k:entry['libraries'] for k,entry in data['drivers'].items()}
    assert opt['samples']['A']==dict(language=base['samples'][0]['vm'],core=suite['baseline'])
    for group in ('language','core'):
        changes=list(diff(*[opt['samples'][k][group] for k in 'AB']))
        if group=='language':
            assert not changes
        else:
            prefix='core::test::array_test::test_'
            assert changes==[
                (prefix+'array_clone','builtin.range_check_builtin',6,2),
                (prefix+'array_clone','gas',11320,4620),
                (prefix+'array_clone','holes',1,9),
                (prefix+'array_clone','steps',110,45),
                (prefix+'span_into_array','builtin.range_check_builtin',8,4),
                (prefix+'span_into_array','gas',18160,11480),
                (prefix+'span_into_array','steps',177,113)]
        print(group, stats(changes))
        for change in changes:
            print(*change)


if __name__=='__main__':
    assert __debug__ and load('source-pins')==sources()
    data=load('results')
    verify_samples(data)
    verify_artifacts(data,'--rebuild' in sys.argv)
    verify_suite(data)
