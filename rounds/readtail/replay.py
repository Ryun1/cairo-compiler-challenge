"""Check individual CASM words, hint shapes and symbolic cursor outputs."""
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from benchmark import HERE, cases, score
sys.path.insert(0,str(HERE.parent/'unitclip'))
import inspect_code
import validate


def record(pc,op,src):
    if src and ('memory[fp + -4]' in src or ' < memory[ap ' in src):
        return validate.hint(pc,op,src,(3,4,8,16,64))
    return inspect_code.record(pc,op,src)


def verify(row):
    starts=row['entries']
    assert starts[0]==0 and starts==sorted(set(starts))
    labels=[int(s) for s in re.findall(r'^.*@F(\d+)\(',row['named'],re.M)]
    assert labels==list(range(len(starts)))
    words,hints=[],[]
    lines=iter(row['casm'].splitlines())
    boundaries=set()
    for line in lines:
        src=None
        if line.startswith('%{'):
            assert line.endswith(' %}')
            src=line[3:-3]
            line=next(lines)
        op,sep,n=line.partition(' // ')
        pc=len(words)
        assert sep and int(n)==pc
        boundaries.add(pc)
        hint=record(pc,op,src)
        if hint is not None:
            hints.append(hint)
        words.extend(inspect_code.wrapper.instruction(op))
    assert set(starts)<=boundaries
    assert words==row['words']
    assert '['+', '.join(hints)+']'==row['hints']
    return [words[a:b] for a,b in zip(starts,starts[1:]+[len(words)],strict=True)]


def statements(arm,row):
    grouped=arm=='B'
    bodies=verify(row)[:len(cases.FRAMES)]
    for tag,code in zip(cases.FRAMES,bodies,strict=True):
        fields,width=cases.CASES[tag]
        assert 0<width<=64 and 1<=max(fields)<16
        assert len(fields)==len(set(fields)) and min(fields)>=0
        assert (max(fields)+1)*width<=64
        title=f'{arm}_{tag}'
        yield f'def {title} : List Nat := {code}'
        n=len(fields)
        ends=[(n,'hit'),(n,'subFail')]
        ends+=[(0,'miss')] if grouped else [(n,'sliceFail')]+[(i,'miss') for i in range(n)]
        for k,label in ends:
            name=f'{title}_{label}_{k}'
            expr=f'Cursor.verifyPath {title} {fields} {width} {k} {str(grouped).lower()} .{label}'
            yield f'theorem {name} : {expr} = true := by decide +kernel'
            yield f'#print axioms {name}'


def prove(rows):
    terms=[(score.HERE/(name+'.lean')).read_text() for name in ('Window','Replay','Bridge')]
    terms+=[(HERE.parent/'projections'/(name+'.lean')).read_text() for name in ('Projection','Sparse')]
    terms.append((HERE.parent/'unitclip/Clip.lean').read_text())
    terms+=[(HERE/(name+'.lean')).read_text() for name in ('Cursor','Paths')]
    terms+=['set_option maxRecDepth 5000','set_option maxHeartbeats 2000000']
    count=45+14+10
    for arm,record in rows.items():
        for row in record['artifacts'].values():
            verify(row)
        block=list(statements(arm,record['artifacts']['frames']))
        terms+=block
        count+=sum(t.startswith('theorem') for t in block)
    with TemporaryDirectory() as d:
        src=Path(d)/'Check.lean'
        src.write_text('\n'.join(terms)+'\n')
        p=subprocess.run(['lean','-DwarningAsError=true',src],text=True,capture_output=True,timeout=240)
        print(p.stdout)
        assert p.returncode==0,p.stderr
        assert p.stdout.count('axioms')==count
        assert 'sorryAx' not in p.stdout and 'native' not in p.stdout
    return count


if __name__=='__main__':
    assert __debug__
    print(prove({k:json.loads((HERE/f'emitted-{k}.json').read_text()) for k in sys.argv[1:] or 'AB'}))
