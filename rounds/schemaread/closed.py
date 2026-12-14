"""Instantiate the complete schema rule for each measured width sequence."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import cases

HERE=Path(__file__).resolve().parent


def entry(name,source,target):
    def width(bits):
        return f'⟨0,{2**int(bits)-1}⟩'
    schema='['+', '.join(f'({width(s)}, {width(t)})' for s,t in zip(source,target,strict=True))+']'
    return f"""
theorem typed_{name} (xs : List Int) :
    original {schema} xs = decode (({schema} : List (Interval × Interval)).map Prod.snd) xs := by
  apply direct
  simp [inside]
#print axioms typed_{name}
"""


def prove():
    body=(HERE.parent/'castchain/Chain.lean').read_text()+(HERE/'Schema.lean').read_text()
    body+='\nnamespace Schema\nopen Chain\n'
    for name,types in cases.CASES.items():
        body+=entry(name,types,cases.WIDTHS[:len(types)])
    body+=entry('exchange',[64,64,64,128],[8,32,16,64])
    body+='end Schema\n'
    with TemporaryDirectory() as tmp:
        file=Path(tmp)/'Checks.lean'
        file.write_text(body)
        run=subprocess.run(['lean','-DwarningAsError=true',file],cwd=HERE,
                           stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
    out=run.stdout
    print(out,end='')
    run.check_returncode()
    assert 'sorry' not in out and 'native' not in out and len(out.splitlines())==15+3+10
    for line in out.splitlines():
        assert line.startswith(("'Chain.","'Schema."))
        if 'depends on axioms: [' in line:
            assert set(line.split('[')[1].strip(']').split(', '))<={'propext','Classical.choice','Quot.sound'}
        else:
            assert 'does not depend on any axioms' in line


if __name__=='__main__':
    assert __debug__
    prove()
