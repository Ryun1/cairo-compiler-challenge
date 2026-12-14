"""Apply the ordinary contiguous reader gate to projection with cursor advancement."""
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'windows'))
import score
import capture_windows as capture
import cases
from score import WORK, ENV, checksum, deployed, digest, sha256

TREES=dict(A='unitclip',B='readtail')
COUNT=dict(reader=10,guards=12,feed=9,matrix=sum(len(cases.lengths(n)) for n in cases.CASES))
ORDER=score.ORDER


def sources():
    files=('benchmark.py','cases.py','reader.cairo','guards.cairo','dispatcher.cairo','trial.cairo',
           '../windows/capture_windows.py')
    with patch.object(score,'HERE',HERE):
        contract=score.contract()
    return {n:digest(HERE/n) for n in files} | {
        '../windows/'+n:h for n,h in score.sources().items()} | {
        'matrix':sha256(cases.source().encode()).hexdigest(),'feed':sha256(contract.encode()).hexdigest()}


def emit(arm):
    with patch.object(capture,'HERE',HERE),patch.object(capture,'matrix',cases):
        return capture.collect(WORK/'elisionrun'/TREES[arm])


def run(task):
    trees={k:WORK/'elisionrun'/p for k,p in TREES.items()}
    if task in TREES:
        return emit(task)
    hashes=sources()
    with patch.object(score,'matrix',cases),patch.object(score,'COUNT',COUNT), \
            patch.object(score,'HERE',HERE),patch.object(score,'sources',lambda:hashes):
        if task=='results':
            return score.collect(trees)
        assert task=='pilot'
        arms={}
        with TemporaryDirectory(dir=WORK/'elisionrun') as tmp:
            folder=Path(tmp)
            score.prepare(folder)
            for k,path in trees.items():
                deployed.link(path,folder/k)
                arms[k]=score.sample(path,folder,k)
                c=arms[k]['contract']
                print(k,c['sierra'],c['bytecode'],c['unsupported'],flush=True)
        return arms


if __name__=='__main__':
    assert __debug__
    task,path=sys.argv[1:]
    out=Path(path)
    assert not out.exists()
    data=run(task)
    with out.open('x') as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write('\n')
