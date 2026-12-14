"""Differential release gates for snapshot loop elimination."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from driver import HERE, ENV, WORK, cli, counters, digest
from measure import diff, host, revision

sys.path.insert(0, str(HERE.parent / "linearmul"))
import deployed

CONFIG = '[crate_roots]\nbroker = "."\n[config.global]\nedition = "2024_07"\n'
ORDER = 'AAAAABBAABBA'
MODES = ('default', 'off', 'pair', 'quad', 'rollback', 'ungassed', 'on')


def contract():
    prefix, sep, _ = (HERE / 'ledger.cairo').read_text().partition('fn send(')
    assert sep
    return prefix + (HERE / 'dispatcher.cairo').read_text()


def selected():
    original = deployed.DRIVER.read_text()
    old = '            InliningStrategy::Default,\n        ))'
    assert original.count(old) == 1
    return original.replace(old, old[:-1]+'.with_unmetered_identity_copy_elision(true))')


def sources():
    paths = ('guards.cairo', 'ledger.cairo', 'dispatcher.cairo', 'meter.cairo', 'execute.rs',
             'driver.py', 'run.py', '../linearmul/deployed.py', '../flow/classes.rs', '../flow/measure.py')
    return {n:digest(HERE / n) for n in paths} | {
        n:sha256(src.encode()).hexdigest() for n,src in (
            ('broker', contract()), ('manifest', CONFIG), ('opted', selected()))}


def checksum(row):
    return sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()


def pins(trees):
    return {k: dict(**revision(t), binary=digest(t / 'target/release/cairo-test'))
            for k,t in trees.items()}


def build(tree, folder, arm):
    c = folder / ('run-' + arm)
    libraries = cli(tree, c, arm == 'B')
    driver = folder / ('class-' + arm)
    classes = deployed.link(tree, driver)
    assert all(classes[name] == libraries[name] for name in set(classes) & set(libraries))
    result = dict(libraries=libraries, classes=classes, test=digest(c), normal=digest(driver))
    if arm == 'B':
        enabled = folder / 'opted'
        code = folder / 'selected.rs'
        code.write_text(selected())
        with patch.object(deployed, 'DRIVER', code):
            assert deployed.link(tree, enabled) == classes
        result['opted'] = digest(enabled)
    return result


def execute(tree, folder, arm, mode):
    def run(*args):
        return subprocess.check_output(args, cwd=tree, env=ENV, timeout=180, text=True)
    vm, statements = {}, {}
    metered = mode != 'ungassed'
    fixtures = [('ledger', 7, HERE/'ledger.cairo', '--starknet'), ('guards', 8, HERE/'guards.cairo')]
    if metered:
        fixtures.append(('broker', 8, folder/'broker', '--starknet'))
    for name,count,*args in fixtures:
        text = run(folder/('run-'+arm), mode, *args)
        statements[name] = int(re.match(r'statements (\d+)\n', text)[1])
        results = counters(text, count, metered)
        assert not vm.keys() & results.keys()
        vm.update(results)
    sample = dict(vm=vm, statements=statements)
    if mode in ('on','default'):
        exe = folder / ('opted' if arm == 'B' and mode == 'on' else 'class-'+arm)
        sample['class'] = json.loads(run(exe, 'broker', folder/'broker'))
    return sample


def controls(tree, folder, arm, rows):
    normal = tree / 'target/release/cairo-test'
    modes = {}
    for mode in ('default', 'ungassed'):
        metered = mode == 'default'
        for name,count,path,flags in (
            ('ledger', 7, HERE/'ledger.cairo', ['-s','--starknet']),
            ('guards', 8, HERE/'guards.cairo', ['-s']),
            ('broker', 8, folder/'broker', ['--starknet'])):
            if name == 'broker' and not metered:
                continue
            cmd = [normal, '--print-resource-usage', *flags, path]
            if not metered:
                cmd.insert(1, '--gas-disabled')
            text = subprocess.check_output(cmd, cwd=tree, env=ENV, timeout=180, text=True)
            raw = counters(text, count, metered)
            assert {n:v for n,v in rows[mode]['vm'].items() if n.startswith(name+'::')} == raw
            modes[f'{mode}-{name}'] = checksum(raw)
    for mode in ('default', 'off', 'rollback', 'on'):
        proc = subprocess.run([folder/('run-'+arm), mode, HERE/'meter.cairo'], cwd=tree,
                              text=True, env=ENV, timeout=180, capture_output=True)
        # The opt-in case intentionally breaches both gas assertions.
        if arm == 'B' and mode == 'on':
            assert proc.returncode and '2 failed' in proc.stderr
            assert '::explicit_charge ... ok' in proc.stdout
            assert '::insufficient ... fail' in proc.stdout
            assert '::sees_charge ... fail' in proc.stdout
            assert 'copy was not charged' in proc.stdout
        else:
            assert proc.returncode == 0
            counters(proc.stdout, 3, True)
        modes['meter-'+mode] = proc.stdout
    return modes


def project(folder):
    root = folder / 'broker'
    root.mkdir()
    (root/'lib.cairo').write_text(contract())
    (root/'cairo_project.toml').write_text(CONFIG)


def generate(trees):
    revisions = pins(trees)
    with TemporaryDirectory(dir=WORK/'elisionrun') as tmp:
        folder = Path(tmp)
        project(folder)
        data = dict(machine=host(), revisions=revisions, sources=sources(),
                    drivers={k:build(t, folder, k) for k,t in trees.items()}, order=ORDER,
                    samples={}, hashes=[], controls={})
        for i,arm in enumerate(ORDER):
            modes = MODES if i in (0,5) else ('default', 'ungassed', 'on')
            rows = data['samples'].setdefault(arm, {})
            for mode in modes:
                sample = execute(trees[arm], folder, arm, mode)
                assert rows.setdefault(mode, sample) == sample
            if i in (0,5):
                data['controls'][arm] = controls(trees[arm], folder, arm, rows)
            data['hashes'].append({k:checksum(rows[k]) for k in modes})
            print(i, arm, ','.join(modes), flush=True)
        assert revisions == pins(trees)
        return data


if __name__ == '__main__':
    assert __debug__
    a,b,path = sys.argv[1:]
    target = Path(path)
    assert not target.exists()
    dirs = dict(A=WORK/'elisionrun'/a, B=WORK/'elisionrun'/b)
    data = generate(dirs)
    with target.open('x') as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write('\n')
