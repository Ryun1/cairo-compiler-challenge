"""Measure fixed-prefix reads in ordinary metered release builds."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import matrix
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'identity'))
from run import WORK, ENV, checksum, deployed, digest, diff, host, pins
from measure import parse

CONFIG='[crate_roots]\nfeed = "."\n[config.global]\nedition = "2024_07"\n'
COUNT=dict(reader=9,guards=12,feed=9,matrix=52)
ORDER='AAAAABBAABBA'


def contract():
    prefix,sep,_=(HERE/'reader.cairo').read_text().partition('#[test]')
    assert sep
    return prefix+(HERE/'dispatcher.cairo').read_text()


def sources():
    names=('score.py','matrix.py','dispatcher.cairo','reader.cairo','guards.cairo',
           '../identity/driver.py','../identity/run.py','../linearmul/deployed.py',
           '../flow/measure.py','../flow/classes.rs')
    return {n:digest(HERE/n) for n in names} | {
        n:sha256(v.encode()).hexdigest() for n,v in (
            ('manifest',CONFIG),('feed',contract()),('matrix',matrix.source()))}


def prepare(folder):
    (folder/'feed').mkdir()
    (folder/'feed/cairo_project.toml').write_text(CONFIG)
    (folder/'feed/lib.cairo').write_text(contract())
    (folder/'matrix.cairo').write_text(matrix.source())


def sample(tree, folder, arm):
    tool=tree/'target/release/cairo-test'
    vm={}
    for name,n in COUNT.items():
        args=['--starknet',folder/'feed'] if name=='feed' else [
            '-s',(folder if name=='matrix' else HERE)/(name+'.cairo')]
        command=[tool,'--print-resource-usage',*args]
        raw=subprocess.check_output(command,cwd=tree,env=ENV,text=True,timeout=240)
        obs=parse(raw,n)
        assert not vm.keys() & obs.keys()
        vm.update(obs)
    code=subprocess.check_output([folder/arm,'feed',folder/'feed'],cwd=tree,env=ENV,text=True,timeout=150)
    return dict(vm=vm,contract=json.loads(code))


def collect(trees):
    data=dict(machine=host(),revisions=pins(trees),sources=sources(),order=ORDER,
              drivers={},samples={},hashes=[])
    with TemporaryDirectory(dir=WORK/'elisionrun') as tmp:
        folder=Path(tmp)
        prepare(folder)
        for k,tree in trees.items():
            data['drivers'][k]=deployed.link(tree,folder/k)
        for i,k in enumerate(ORDER):
            obs=sample(trees[k],folder,k)
            assert data['samples'].setdefault(k,obs)==obs
            data['hashes'].append(checksum(obs))
            print(i,k,data['hashes'][-1],flush=True)
        assert data['revisions']==pins(trees)
    return data


if __name__=='__main__':
    assert __debug__
    a,b,out=sys.argv[1:]
    target=Path(out)
    assert not target.exists()
    data=collect(dict(A=WORK/'elisionrun'/a,B=WORK/'elisionrun'/b))
    with target.open('x') as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write('\n')
