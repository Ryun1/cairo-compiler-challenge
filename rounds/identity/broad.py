"""Exercise the additional metering policy with standard corelib and language tests."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from run import HERE, ENV, WORK, checksum, cli, counters, digest, host, pins
from measure import PROJECT, diff
import core

sys.path.insert(0, str(HERE.parent/'language'))
import examples


def sample(tree, exe, cases, mode):
    def run(*args):
        return subprocess.check_output([exe, mode, *args],env=ENV,cwd=tree,text=True,timeout=600)
    lang = counters(run(cases), 59, True)
    apps = counters(run(PROJECT,'--starknet'),87,True)
    suite = core.counters(run('corelib'))
    assert len(lang|apps|suite) == 884
    return dict(language=lang|apps, core=suite)


def collect(trees):
    data = dict(machine=host(),revisions=pins(trees),order='ABBA',libraries={},hashes=[],samples={})
    with TemporaryDirectory(dir=WORK/'elisionrun') as tmp:
        folder = Path(tmp)
        cases = folder/'cases.cairo'
        cases.write_text(examples.source())
        data['source'] = digest(cases)
        for k,t in trees.items():
            data['libraries'][k] = cli(t, folder/k, k=='B')
        for arm in data['order']:
            mode = 'default' if arm=='A' else 'on'
            row = sample(trees[arm], folder/arm, cases, mode)
            assert row == data['samples'].setdefault(arm,row)
            data['hashes'].append(checksum(row))
            print(arm, data['hashes'][-1], flush=True)
        assert data['revisions']==pins(trees)
    return data


if __name__=='__main__':
    assert __debug__
    a,b=sys.argv[1:]
    path=HERE/'opted-suite.json'
    assert not path.exists()
    data=collect(dict(A=WORK/'elisionrun'/a,B=WORK/'elisionrun'/b))
    with path.open('x') as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write('\n')
    for name in ('core','language'):
        for change in diff(*[data['samples'][k][name] for k in 'AB']):
            print(*change)
