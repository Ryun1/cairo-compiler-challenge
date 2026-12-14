"""Reuse the word-level window interpreter with independent field-order expectations."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from projection import HERE, cases, score
import validate

LENGTHS=(3,4,8,16,64)


def verify(row):
    return validate.verify(row,LENGTHS)


def conditions(arm,codes):
    grouped=arm=='B'
    for shape,words in zip(cases.FRAMES,codes,strict=True):
        fields,size=cases.CASES[shape]
        assert 3<=len(fields)==len(set(fields)) and min(fields)>=0
        assert max(fields)<16 and (max(fields)+1)*size<=64
        n=len(fields)
        ks=[0,n] if grouped else range(n+1)
        title=f'{arm}_{shape}'
        yield f'def {title} : List Nat := {words}'
        for k in ks:
            name=f'{title}_{k}'
            statement=f'Sparse.verify {title} {fields} {size} {k} {str(grouped).lower()}'
            yield f'theorem {name} : {statement} = true := by decide +kernel'
            yield f'#print axioms {name}'


def prove(arms):
    statements=[(score.HERE/(name+'.lean')).read_text() for name in ('Window','Replay','Bridge')]
    statements.extend((HERE/(name+'.lean')).read_text() for name in ('Projection','Sparse'))
    statements.extend(['set_option maxRecDepth 5000','set_option maxHeartbeats 2000000'])
    count=18+10+8+9
    for arm,row in arms.items():
        codes=verify(row['artifacts']['frames'])
        terms=list(conditions(arm,codes))
        count+=sum(t.startswith('theorem') for t in terms)
        statements.extend(terms)
    with TemporaryDirectory() as tmp:
        p=Path(tmp)/'Proof.lean'
        p.write_text('\n'.join(statements)+'\n')
        proc=subprocess.run(['lean','-DwarningAsError=true',p],text=True,timeout=180,capture_output=True)
        print(proc.stdout)
        assert not proc.returncode,proc.stderr
        assert proc.stdout.count('axioms')==count
        assert 'sorryAx' not in proc.stdout and 'native' not in proc.stdout
    return count
