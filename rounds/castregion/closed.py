"""Check the abstract move and instantiate multi-input proofs with Lean."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import cases

HERE=Path(__file__).resolve().parent
MISS={'cross','signed','turn'}


def interval(t):
    lo,hi=cases.bounds(t)
    return f'⟨{lo},{hi}⟩'


def entry(name,types):
    root,*prior,final=types
    prior='['+', '.join(map(interval,prior[::-1]))+']'
    narrow=interval(final)
    wide=interval(root)
    return f"""
theorem {name} (x : Int) (mid : Option α) (body : Int → α → Option β) :
    inside {narrow} {wide} ∧
    ({prior} : List Interval).foldr (fun w k => guard w x k)
      (mid.bind fun y => guard {narrow} x (body x y)) =
      guard {narrow} x (mid.bind fun y => body x y) := by
  refine ⟨?_, allWidths _ _ _ ?_ _ _⟩
  all_goals simp [inside,chain]
#print axioms {name}
"""


def prove():
    body=(HERE.parent/'castchain/Chain.lean').read_text()+(HERE/'Region.lean').read_text()
    body+='\nnamespace Region\nopen Chain\n'
    n=0
    for name,types in cases.CASES.items():
        if name not in MISS:
            body+=entry('matrix_'+name,types)
            n+=1
    body+=entry('liveFirst',['u128','u64','u8'])
    body+=entry('liveSecond',['u128','u64','u32'])
    wide=interval('u64')
    x=interval('u8')
    y=interval('u32')
    body+=f"""
theorem decoded (read : α → Option (Int × α)) (state : α) :
    pair {wide} {wide} {x} {y} read state = compressed {x} {y} read state := by
  apply records
  all_goals simp [inside]
#print axioms decoded
end Region
"""
    assert n==8
    with TemporaryDirectory() as tmp:
        file=Path(tmp)/'Checks.lean'
        file.write_text(body)
        run=subprocess.run(['lean','-DwarningAsError=true',file],cwd=HERE,
                           stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
    out=run.stdout
    print(out,end='')
    run.check_returncode()
    assert 'sorry' not in out and 'native' not in out and len(out.splitlines())==15+6+n+3
    for line in out.splitlines():
        assert line.startswith(("'Chain.","'Region."))
        if 'depends on axioms: [' in line:
            assert set(line.split('[')[1].strip(']').split(', '))<={'propext','Classical.choice','Quot.sound'}
        else:
            assert 'does not depend on any axioms' in line


if __name__=='__main__':
    assert __debug__
    prove()
