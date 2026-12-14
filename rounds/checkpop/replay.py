"""Symbolic stack and pointer checks for both feasible pop paths."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from benchmark import HERE, cases
sys.path.insert(0,str(HERE.parent/'unitclip'))
from inspect_code import verify


def conditions(arm,module,row):
    guarded=arm=='A'
    spec=cases.FRAMES if module=='frames' else [('front',1),('back',2),('front',1)]
    for i,((direction,w),code) in enumerate(zip(spec,verify(row)[:len(spec)],strict=True)):
        front=direction=='front'
        title=f'{arm}_{module}_{i}'
        yield f'def {title} : List Nat := {code}'
        for has in (True,False):
            label='ok' if has else 'empty'
            zero='value 0'
            option=zero if has else 'value 1'
            start='pointer 0 0'
            end=f'pointer {w} 0'
            hit=[f'item 0 {j}' if front else f'item {w} ({j-w})' for j in range(w)]
            item=hit if has else [zero]*w
            rest=[f'pointer 0 {w}',end] if front else [start,f'pointer {w} ({-w})']
            if module=='trial' and i==0:
                out=[zero,option]+item
            elif module=='trial' and i==2:
                out=[zero]+(rest if has else [start,end])+[option]+item
            else:
                out=[zero,option]+item+(rest if has else [zero,zero])
            count=2 if guarded and has else 1
            state=f'{{ width := {w}, has := {str(has).lower()} }}'
            expected=f"({count},[{', '.join(out)}])"
            name=f'{title}_{label}'
            expr=f'run {title} {len(out)} 80 {state}'
            yield f'theorem {name} : {expr} = some {expected} := by decide +kernel'
            yield f'#print axioms {name}'


def prove(arms):
    terms=[(HERE.parent/'unitclip/Clip.lean').read_text()]
    terms.extend((HERE/(name+'.lean')).read_text() for name in ('Guard','Pop'))
    terms+=['open Pop Pop.Cell','set_option maxRecDepth 5000','set_option maxHeartbeats 2000000']
    count=22
    for arm,record in arms.items():
        for module,row in record['artifacts'].items():
            packet=list(conditions(arm,module,row))
            count+=sum(t.startswith('theorem') for t in packet)
            terms+=packet
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'Check.lean'
        path.write_text('\n'.join(terms)+'\n')
        out=subprocess.run(['lean','-DwarningAsError=true',path],text=True,timeout=190,capture_output=True)
        print(out.stdout)
        assert out.returncode==0,out.stderr
        assert out.stdout.count('axioms')==count
        assert 'sorryAx' not in out.stdout and 'native' not in out.stdout
    return count


if __name__=='__main__':
    assert __debug__
    print(prove({k:json.loads((HERE/f'emitted-{k}.json').read_text()) for k in sys.argv[1:] or 'AB'}))
