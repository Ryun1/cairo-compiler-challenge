"""Instantiate the Lean interval rule on every positive typed shape."""
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import cases
import replay

HERE=Path(__file__).resolve().parent
MISS={'widen','negative','turn'}
TRIAL_MISS={'field_signed','different'}


def interval(t):
    lo,hi=cases.bounds(t)
    return f'⟨{lo},{hi}⟩'


def entry(name,types):
    root,*prior,final=types
    prior='['+', '.join(map(interval,prior[::-1]))+']'
    narrow=interval(final)
    wide=interval(root)
    return f"""
theorem {name} (x : Int) :
    inside {narrow} {wide} ∧
    validate x (({prior} : List Interval).reverse ++ [{narrow}]) =
      direct x {prior} {narrow} := by
  refine ⟨?_, equivalent _ _ _ ?_⟩
  all_goals simp [inside, chain]
#print axioms {name}
"""


def prove():
    body=(HERE/'Chain.lean').read_text()+'\nnamespace Chain\n'
    n=0
    for group,shapes,skip in (('matrix',cases.CASES,MISS),('trial',replay.TRIAL,TRIAL_MISS)):
        for name,types in shapes.items():
            if name not in skip:
                body+=entry(group+'_'+name,types)
                n+=1
    assert n==13
    body+='end Chain\n'
    with TemporaryDirectory() as tmp:
        file=Path(tmp)/'Checks.lean'
        file.write_text(body)
        run=subprocess.run(['lean','-DwarningAsError=true',file],cwd=HERE,
                           stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
    out=run.stdout
    print(out,end='')
    run.check_returncode()
    assert 'sorry' not in out and 'native' not in out and len(out.splitlines())==15+n
    for line in out.splitlines():
        assert line.startswith("'Chain.")
        if 'depends on axioms: [' in line:
            assert set(line.split('[')[1].strip(']').split(', '))<={'propext','Classical.choice','Quot.sound'}
        else:
            assert 'does not depend on any axioms' in line


if __name__=='__main__':
    assert __debug__
    prove()
