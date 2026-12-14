"""Reapply the pinned contiguous reader harness to the sparse field workload."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'windows'))
import score
import capture_windows as capture
import cases
from score import WORK, deployed, digest, checksum, sha256

TREES=dict(A='windows',B='projections')
COUNT=dict(reader=9,guards=12,feed=9,matrix=sum(len(cases.lengths(k)) for k in cases.CASES))
ORDER=score.ORDER


def contract():
    with patch.object(score,'HERE',HERE):
        return score.contract()


def sources():
    files=('projection.py','cases.py','reader.cairo','dispatcher.cairo','trial.cairo',
           '../windows/guards.cairo','../windows/capture_windows.py')
    return {n:digest(HERE/n) for n in files} | {
        '../windows/'+n:h for n,h in score.sources().items()} | {
        'matrix':sha256(cases.source().encode()).hexdigest(),'feed':sha256(contract().encode()).hexdigest()}


def prepare(folder):
    for name,path in [('reader.cairo',HERE),('guards.cairo',score.HERE)]:
        (folder/name).write_text((path/name).read_text())
    with patch.object(score,'HERE',HERE),patch.object(score,'matrix',cases):
        original_prepare(folder)


def sample(tree, folder, arm):
    with patch.object(score,'COUNT',COUNT),patch.object(score,'HERE',folder):
        return original_sample(tree,folder,arm)


original_prepare=score.prepare
original_sample=score.sample


def collect():
    trees={k:WORK/'elisionrun'/p for k,p in TREES.items()}
    with patch.object(score,'prepare',prepare),patch.object(score,'sample',sample):
        result=score.collect(trees)
    result['sources']=sources()
    return result


def emit(arm):
    with patch.object(capture,'HERE',HERE),patch.object(capture,'matrix',cases):
        return capture.collect(WORK/'elisionrun'/TREES[arm])


def pilot():
    arms={}
    with TemporaryDirectory(dir=WORK/'elisionrun') as tmp:
        folder=Path(tmp)
        prepare(folder)
        for k,tree in TREES.items():
            path=WORK/'elisionrun'/tree
            deployed.link(path,folder/k)
            arms[k]=sample(path,folder,k)
            c=arms[k]['contract']
            print(k,c['sierra'],c['bytecode'],c['unsupported'],flush=True)
    return arms


if __name__=='__main__':
    assert __debug__
    task,path=sys.argv[1:]
    out=Path(path)
    assert task in ('pilot','results','A','B') and not out.exists()
    data=pilot() if task=='pilot' else collect() if task=='results' else emit(task)
    with out.open('x') as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write('\n')
