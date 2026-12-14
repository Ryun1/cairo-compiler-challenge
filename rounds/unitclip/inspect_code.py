"""Reassemble every retained instruction and regenerate every hint independently."""
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from benchmark import HERE
from views_check import wrapper

BOUNDS=int.from_bytes(b'Index out of bounds','big')
UNDERFLOW=int.from_bytes(b'u32_sub Overflow','big')


def cell(k):
    return f'CellRef {{ register: AP, offset: {k} }}'


def record(pc,op,src):
    if src=='memory[ap + 0] = segments.add()':
        assert op=='ap += 1;'
        desc=f'AllocSegment {{ dst: {cell(0)} }}'
    elif src=='memory[ap + -1] = memory[ap + 0] < 4294967296':
        assert op.endswith(' if [ap + -1] != 0, ap++;')
        imm='Immediate(BigIntAsHex { value: 4294967296 })'
        desc=f'TestLessThan {{ lhs: Deref({cell(0)}), rhs: {imm}, dst: {cell(-1)} }}'
    elif op.endswith(' if [ap + 0] != 0, ap++;'):
        assert src
        get=re.fullmatch(r'memory\[ap \+ 0\] = memory\[ap \+ -1\] <= memory\[ap \+ (-[23])\]',src)
        assert get
        desc=(f'TestLessThanOrEqual {{ lhs: Deref({cell(-1)}), '
              f'rhs: Deref({cell(get[1])}), dst: {cell(0)} }}')
    else:
        assert src is None
        return None
    return f'({pc}, [Core(Core({desc}))])'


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
        words.extend(wrapper.instruction(op))
    assert set(starts)<=boundaries
    assert words==row['words']
    assert '['+', '.join(hints)+']'==row['hints']
    return [words[a:b] for a,b in zip(starts,starts[1:]+[len(words)],strict=True)]


def opt(x):
    return 'none' if x is None else f'some ({x})'


def conditions(arm,module,row):
    paid=arm=='A'
    methods=4 if module=='frames' else 3
    zero='scalar 0 0'
    one='scalar 0 1'
    title=arm+'_'+module
    words=row['words']
    locs=re.findall(r'\((\d+), \[Core\(Core\(AllocSegment',row['hints'])
    assert len(locs)<=1
    alloc=int(locs[0]) if locs else len(words)
    yield f'def {title} : List Nat := {words}'
    for index,pc in enumerate(row['entries'][:methods]):
        checked=module=='frames'
        first=not checked and index==2
        front=index%2==0
        size=2 if checked and index>=2 else 1
        cut=0 if front else size
        for label in (['empty','ok','invalid'] if paid else ['empty','ok']):
            has=label!='empty'
            invalid=label=='invalid'
            hint=opt(str(not invalid).lower() if paid and has else None)
            check=opt(f'scalar 0 ({-cut-1 if invalid else cut})' if paid and has else None)
            payload=None
            tested=2 if first and has and paid else 1
            if invalid or (not has and not checked):
                payload=f'scalar 0 {BOUNDS if first or invalid else UNDERFLOW}'
                out=[one]+([zero] if checked or first else [])+['panicPtr 0','panicPtr 1']
            elif not has:
                out=[zero,one,zero,zero]
            else:
                out=[zero]+([zero] if checked else ['element'] if first else [])
                out+=[f'ptr 0 {size-cut}',f'ptr {size} ({-cut})']
            # Both signatures include the implicit RC pointer. B forwards it intact.
            out=[f'rc {int(paid and has)}']+out
            init=f'init {pc} {size} {str(has).lower()} ({hint})'
            expected=f"⟨[{', '.join(out)}],{tested},{check},{opt(payload)}⟩"
            tag=f'{title}_{index}_{label}'
            expr=f'run {title} {alloc} {len(out)} 65 ({init})'
            yield f'theorem {tag} : {expr} = some {expected} := by decide +kernel'
            yield f'#print axioms {tag}'


def prove(arms):
    statements=[(HERE/(name+'.lean')).read_text() for name in ('Clip','Image')]
    statements+=['open Image Image.Cell','set_option maxRecDepth 5000','set_option maxHeartbeats 2000000']
    count=14
    for k,record in arms.items():
        for module,row in record['artifacts'].items():
            verify(row)
            terms=list(conditions(k,module,row))
            statements+=terms
            count+=sum(t.startswith('theorem') for t in terms)
    with TemporaryDirectory() as tmp:
        p=Path(tmp)/'Check.lean'
        p.write_text('\n'.join(statements)+'\n')
        result=subprocess.run(['lean','-DwarningAsError=true',p],text=True,timeout=180,capture_output=True)
        print(result.stdout)
        assert result.returncode==0,result.stderr
        assert result.stdout.count('axioms')==count
        assert 'sorryAx' not in result.stdout and 'native' not in result.stdout
    return count


if __name__=='__main__':
    import sys
    assert __debug__
    print(prove({k:json.loads((HERE/f'emitted-{k}.json').read_text()) for k in sys.argv[1:] or 'AB'}))
