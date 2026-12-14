"""Check four compiled view entry points independently of the optimizer."""
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from driver import HERE, digest

sys.path.insert(0, str(HERE.parent/'dynamic'))
from certificate import paths, record, wrapper

NAMES = ['copied','cloned','duplicate','pushed']


def compare_hint(pc, cost):
    lhs = f"Immediate(BigIntAsHex {{ value: {cost} }})"
    rhs = "Deref(CellRef { register: FP, offset: -7 })"
    dst = "CellRef { register: AP, offset: 0 }"
    msg = f"TestLessThanOrEqual {{ lhs: {lhs}, rhs: {rhs}, dst: {dst} }}"
    return f"({pc}, [Core(Core({msg}))])"


def assemble(program):
    ops,n = paths.parse(program['casm'])
    words,hints = [],[]
    for pc,(op,inc,hint,size) in ops.items():
        assert len(words) == pc
        backwards = re.fullmatch(r"call rel (-\d+)", op)
        if backwards:
            part = wrapper.instruction("call rel 0;")
            part[1] = int(backwards[1])
        else:
            part = wrapper.instruction(op + (", ap++" if inc else "") + ";")
        assert len(part) == size
        words.extend(part)
        if hint is not None:
            test = re.fullmatch(r"\[ap \+ 0\] = (\d+) <= \[fp \+ -7\]",hint)
            hints.append(compare_hint(pc, int(test[1])) if test else record(pc, hint))
    assert len(words) == n
    assert words == program['words']
    assert program['hints'] == "["+", ".join(hints)+"]"
    return words,hints


def body(source, kind, public):
    header = re.findall(rf'^{kind}::{kind}::(\w+)@F(\d+)\(.*',source,re.M)
    assert header == [(n,str(i)) for i,n in enumerate(public)]
    functions = re.split(r'^F\d+:$', source, flags=re.M)[1:]
    return {name:re.findall(r'^(array_new|array_append|function_call|array_snapshot_pop_front|'
                            r'withdraw_gas|array_len|array_get)[<(]',functions[i],re.M)
            for i,name in enumerate(public)}


def verify(program, original, gas):
    words,hints=assemble(program)
    calls=body(program['named'], 'views', NAMES)
    if original:
        expected = [0,26,52,78,104,152,208,256,310,315] if gas else [0,9,18,27,36,55,78,97]
        alloc = '[ap + 0] = segments.add()'
        want = [record(pc,alloc) for pc in expected[:4]]
        if gas:
            want += [compare_hint(pc,cost) for pc,cost in zip(expected[4:8],[1570,1770,1570,1570])]
            want += [record(315,alloc)]
        assert hints == want
        assert all(v == ['array_new','function_call'] for v in calls.values()), calls
    else:
        expected = [0,7,14,21] if gas else [0,3,6,9]
        assert hints == []
        assert all(v == [] for v in calls.values()), calls
    assert expected == program['entries'], program['entries']
    return words


def lean(evidence):
    statements = [(HERE/'Copy.lean').read_text(), (HERE/'Layouts.lean').read_text()]
    for name,original,gas,program in evidence:
        words=verify(program,original,gas)
        term = ('before' if original else 'after') + (' true' if gas else ' false')
        statements += [f'def {name} : ViewCode.Words := {words}',
                       f'theorem {name}Verified : ViewCode.{term} = {name} := by decide +kernel',
                       f'#print axioms {name}Verified']
    with TemporaryDirectory() as folder:
        path = Path(folder)/"Proof.lean"
        path.write_text("\n".join(statements))
        result=subprocess.run(['lean','-DwarningAsError=true',path],text=True, timeout=180,
                              capture_output=True)
        print(result.stdout)
        assert not result.returncode, result.stderr
        assert result.stdout.count('axioms') == 19+len(evidence)
        assert 'sorryAx' not in result.stdout and 'native' not in result.stdout


def mutations(program):
    certified,_ = assemble(program)
    for i in range(len(certified)):
        words = certified.copy()
        words[i] ^= 1
        try:
            assemble(dict(program,words=words))
        except AssertionError:
            continue
        raise AssertionError('accepted corrupt bytecode')
    return len(certified)
