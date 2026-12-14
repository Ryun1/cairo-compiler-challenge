"""Each sampled instruction and hint is checked without running the optimizer."""
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from score import HERE
from views_check import wrapper

NAMES = ('score','set','twice','increase','decrease','increment','decrement')


def cell(reg,off):
    return f'CellRef {{ register: {reg.upper()}, offset: {off} }}'


def imm(n):
    return f'Immediate(BigIntAsHex {{ value: {n} }})'


def plus(a,b):
    return f'BinOp(BinOpOperand {{ op: Add, a: {a}, b: {b} }})'


def wrap(pc,desc):
    return f'({pc}, [Core(Core({desc}))])'


def hint(pc,line,index):
    ptr=-4 if index in (2,5,6) else -5
    mem=re.fullmatch(r'\[(fp|ap) \+ (-?\d+)\] = \[\[fp \+ (-?\d+)\] \+ (\d+)\];',line)
    if mem and int(mem[3])==ptr:
        reg,val,off=mem[1],int(mem[2]),int(mem[4])
        base=f'memory[fp + {ptr}]'
        name=f'memory[{reg} + {val}]'
        entry=off%3==0
        assert off in (0,2,3,5)
        n=off if entry else off+1
        loc=base+(f' + {n}' if n else '')
        d=cell('fp',ptr)
        dp=plus(d,imm(n)) if n else f'Deref({d})'
        code=f'dict_tracker = __dict_manager.get_tracker({loc})\n'
        if entry:
            assert reg=='fp' and val==ptr+1
            code+='dict_tracker.current_ptr += 3\n'
            code+=f'memory[{loc} + 1] = dict_tracker.data[{name}]'
            op='Felt252DictEntryInit'
            param='key'
        else:
            code+=f'dict_tracker.data[memory[{loc} - 3]] = {name}'
            op='Felt252DictEntryUpdate'
            param='value'
        desc=f'{op} {{ dict_ptr: {dp}, {param}: Deref({cell(reg,val)}) }}'
        return code,wrap(pc,desc)
    branch=re.fullmatch(r'jmp rel \d+ if \[ap \+ (-?\d+)\] != 0, ap\+\+;',line)
    if branch:
        assert index>=3
        dst=int(branch[1])
        src=cell('ap',dst-1 if index==3 else dst+1)
        if index==3:
            n=2**64
            lhs=plus(src,f'Deref({cell("fp",-3)})')
            text=f'(memory[ap + {dst-1}] + memory[fp + -3]) % PRIME'
        else:
            n=2**32
            lhs=f'Deref({src})'
            text=f'memory[ap + {dst+1}]'
        code=f'memory[ap + {dst}] = {text} < {n}'
        desc=f'TestLessThan {{ lhs: {lhs}, rhs: {imm(n)}, dst: {cell("ap",dst)} }}'
        return code, wrap(pc,desc)
    return None,None


def verify(row):
    starts=row['entries']
    assert len(starts)==7 and starts[0]==0 and starts==sorted(set(starts))
    assert re.findall(r'^views::views::(\w+)@F\d+\(',row['named'],re.M)==list(NAMES)
    words,hints=[],[]
    lines=iter(row['casm'].splitlines())
    boundaries=set()
    for line in lines:
        src=None
        if line.startswith('%{'):
            if line=='%{':
                parts=[]
                while (part:=next(lines))!='%}':
                    parts.append(part)
                src='\n'.join(parts)
            else:
                assert line.endswith(' %}')
                src=line[3:-3]
            line=next(lines)
        op,sep,n=line.partition(' // ')
        pc=len(words)
        assert sep and int(n)==pc
        boundaries.add(pc)
        index=sum(t<=pc for t in starts)-1
        want,record=hint(pc,op,index)
        assert src==want, (pc,src,want)
        if record is not None:
            hints.append(record)
        words.extend(wrapper.instruction(op))
    assert set(starts)<=boundaries
    assert words==row['words']
    assert '['+', '.join(hints)+']'==row['hints']
    return [words[a:b] for a,b in zip(starts,starts[1:]+[len(words)],strict=True)]


def obligation(arm,index,success,words):
    plans=1 if arm!='A' else 2
    if index==0:
        image=f'⟨{plans}, value 1 1 0, old, none, none⟩'
    elif index==1:
        image=f'⟨{plans}, amount, amount, none, none⟩'
    elif index==2:
        image=f'⟨{plans}, old, value 2 0 0, none, none⟩'
    elif index in (3,4):
        n=1 if arm=='C' or not success else 2
        k='1' if index==3 else '(-1)'
        out=f'value 1 {k} 0' if success else 'old'
        guard={3:('(-U)','(R-U)'),4:('R','0')}[index][success]
        image=f'⟨{n}, {out}, value 0 0 {int(success)}, some (value 1 {k} {guard}), none⟩'
    else:
        n=1 if arm=='C' or not success else 2
        k='1' if index==5 else '(-1)'
        out=f'value 1 0 {k}' if success else 'old'
        test='value 1 0 (1-L)' if index==5 else 'old'
        image=f'⟨{n}, {out}, value 0 0 {int(success)}, none, some ({test})⟩'
    name=arm+NAMES[index]+('Hit' if success else 'Miss' if index>=3 else '')
    side=str(success).lower()
    return (f'theorem {name} : run {words} {side} 40 (init {index}) = some {image} := by decide +kernel\n'
            f'#print axioms {name}')


def prove(arms):
    statements=[(HERE/'Entries.lean').read_text(),(HERE/'Replay.lean').read_text(),'open Replay Replay.Cell']
    count=26
    for arm,data in arms.items():
        image=data['artifacts']['views-on']
        programs=verify(image)
        for i,words in enumerate(programs):
            for take in ((False,True) if i>=3 else (False,)):
                statements.append(obligation(arm,i,take,words))
                count+=1
    with TemporaryDirectory() as tmp:
        p=Path(tmp)/'Check.lean'
        p.write_text('\n'.join(statements)+'\n')
        proc=subprocess.run(['lean','-DwarningAsError=true',p],text=True,capture_output=True,timeout=180)
        print(proc.stdout)
        assert not proc.returncode,proc.stderr
        assert proc.stdout.count('axioms')==count
        assert 'sorryAx' not in proc.stdout and 'native' not in proc.stdout


if __name__=='__main__':
    import sys
    assert __debug__
    prove({arm:json.loads((HERE/f'emitted-{arm}.json').read_text()) for arm in sys.argv[1:] or 'ABC'})
