"""Compare linear state through accepted and rejected frame decoders."""
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
from pathlib import Path

import emit
from run import ENV, HERE, ORDER, ROOT, checksum, diff, digest, host, parse, pins


def collect(trees):
    src = HERE/'state.cairo'
    data = dict(machine=host(), revisions=pins(trees), source=digest(src), order=ORDER,
                samples={}, hashes=[], metrics={})
    with TemporaryDirectory(dir=ROOT) as tmp:
        for arm,tree in trees.items():
            data['metrics'][arm] = emit.static(tree, Path(tmp), 'state')
        for arm in ORDER:
            tree = trees[arm]
            out = subprocess.check_output([tree/'target/release/cairo-test',
                                           '--print-resource-usage','-s',src],
                                          cwd=tree,text=True,env=ENV,timeout=120)
            row = parse(out, 5)
            assert data['samples'].setdefault(arm, row) == row
            data['hashes'].append(checksum(row))
    assert pins(trees) == data['revisions']
    return data


def review(data, revisions):
    assert data['revisions'] == dict(A=revisions['C'],B=revisions['D'])
    assert data['source'] == digest(HERE/'state.cairo')
    assert data['order'] == ORDER
    assert data['hashes'] == [checksum(data['samples'][k]) for k in ORDER]
    a,b = [data['metrics'][k]['ops'] for k in 'AB']
    assert a['state'][-1] == 'u32_eq'
    assert b['state'] == ['array_snapshot_pop_front','array_len','u32_to_felt252',
                          'felt252_sub','felt252_is_zero']
    for name in ('swap','different'):
        assert a[name] == b[name] and b[name][-1] == 'u32_eq'
    assert set(data['samples']['A']) == {
        'state::state::'+n for n in ('empty','complete','short','malicious','extra')}
    return list(diff(*[data['samples'][k] for k in 'AB']))


if __name__ == '__main__':
    assert __debug__
    before,after = sys.argv[1:]
    data = collect(dict(A=ROOT/before,B=ROOT/after))
    for row in review(data, dict(C=data['revisions']['A'],D=data['revisions']['B'])):
        print(*row)
    with (HERE/'state.json').open('x') as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write('\n')
