"""Independent assembly and proof of the retained immutable window reads."""
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from score import HERE
from views_check import wrapper

SHAPES = ((3,1), (4,1), (8,1), (4,2))


def cell(reg,off):
    return f'CellRef {{ register: {reg.upper()}, offset: {off} }}'


def hint(pc,op,src,lengths):
    dst=cell('ap',0)
    if src=='memory[ap + 0] = segments.add()':
        desc=f'AllocSegment {{ dst: {dst} }}'
    elif op.endswith('if [ap + 0] != 0, ap++;'):
        assert src
        get=re.fullmatch(r'memory\[ap \+ 0\] = memory\[ap \+ (-\d+)\] < memory\[ap \+ (-\d+)\]',src)
        if get:
            assert sorted(get.groups())==['-1','-2']
            desc=(f'TestLessThan {{ lhs: Deref({cell("ap",get[1])}), '
                  f'rhs: Deref({cell("ap",get[2])}), dst: {dst} }}')
        else:
            read=re.fullmatch(r'memory\[ap \+ 0\] = memory\[fp \+ -4\] \+ (\d+) <= memory\[fp \+ -3\]',src)
            assert read and int(read[1]) in lengths
            lhs=(f'BinOp(BinOpOperand {{ op: Add, a: {cell("fp",-4)}, '
                 f'b: Immediate(BigIntAsHex {{ value: {read[1]} }}) }})')
            desc=(f'TestLessThanOrEqualAddress {{ lhs: {lhs}, '
                  f'rhs: Deref({cell("fp",-3)}), dst: {dst} }}')
    else:
        assert src is None
        return None
    return f'({pc}, [Core(Core({desc}))])'


def verify(row,lengths=(3,4,8)):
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
        record=hint(pc,op,src,lengths)
        if record is not None:
            hints.append(record)
        words.extend(wrapper.instruction(op))
    assert set(starts)<=boundaries
    assert words==row['words']
    assert '['+', '.join(hints)+']'==row['hints']
    return [words[a:b] for a,b in zip(starts,starts[1:]+[len(words)],strict=True)]


def conditions(arm,codes):
    grouped=arm=='B'
    for (n,size),words in zip(SHAPES,codes,strict=True):
        ks=[0,n] if grouped else range(n+1)
        title=f'{arm}_{n}_{size}'
        yield f'def {title} : List Nat := {words}'
        for k in ks:
            name=f'{title}_{k}'
            statement=f'Replay.exact {title} {str(grouped).lower()} {n} {size} {k}'
            yield f'theorem {name} : {statement} = true := by decide +kernel'
            yield f'#print axioms {name}'


def prove(arms):
    statements=[(HERE/(name+'.lean')).read_text() for name in ('Window','Replay','Bridge')]
    statements.extend(['set_option maxRecDepth 5000','set_option maxHeartbeats 2000000'])
    for arm in 'AB':
        codes=verify(arms[arm]['artifacts']['frames'])
        statements.extend(conditions(arm,codes))
    with TemporaryDirectory() as tmp:
        file=Path(tmp)/'Proof.lean'
        file.write_text('\n'.join(statements)+'\n')
        result=subprocess.run(['lean','-DwarningAsError=true',file],timeout=180,
                              text=True,capture_output=True)
        print(result.stdout)
        assert not result.returncode, result.stderr
        assert result.stdout.count('axioms')==18+10+23+8
        assert 'sorryAx' not in result.stdout and 'native' not in result.stdout
