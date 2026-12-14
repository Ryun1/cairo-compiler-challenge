"""Compile all arms from pinned local release archives and compare VM counters."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'identity'))
import driver
import run
import broad
from run import ENV, WORK, checksum, digest, diff, host, pins

TREES = dict(A='frameproof', B='entries', C='entryguard')
MODES = ('default', 'off', 'rollback', 'on', 'ungassed', 'ungassed-on')
ORDER = 'AAAA' + 'ABBA' * 2 + 'ACCA' * 2 + 'BCCB' * 2
CONFIG = '[crate_roots]\nsettlement = "."\n[config.global]\nedition = "2024_07"\n'


def contract():
    prefix, sep, _ = (HERE/'balances.cairo').read_text().partition('#[test]')
    assert sep
    return prefix + (HERE/'dispatcher.cairo').read_text()


def policy(text):
    old = 'with_unmetered_identity_copy_elision'
    assert text.count(old) == 1
    return (text.replace(old, 'with_dictionary_entry_fusion')
            .replace('struct_deconstruct','felt252_dict_entry_get')
            .replace('"on" | "rollback"', '"on" | "ungassed-on" | "rollback"')
            .replace('mode != "ungassed"', '!mode.starts_with("ungassed")')
            .replace('if mode == "default"', 'if matches!(mode, "default" | "ungassed")')
            .replace('identity copies', 'dictionary operations'))


def sources():
    paths = ('guards.cairo', 'balances.cairo', 'dispatcher.cairo', 'gas.cairo', 'score.py',
             '../identity/execute.rs', '../identity/driver.py', '../identity/run.py',
             '../linearmul/deployed.py', '../flow/classes.rs', '../flow/measure.py',
             '../identity/broad.py', '../flow/core.py', '../language/examples.py')
    return {n:digest(HERE/n) for n in paths} | {
        n:sha256(src.encode()).hexdigest() for n,src in (
            ('settlement', contract()), ('manifest', CONFIG), ('opted', policy(run.selected())),
            ('test',policy((driver.HERE/'execute.rs').read_text())))}


def build(tree, folder, arm):
    folder.mkdir()
    (folder/'settlement').mkdir()
    (folder/'settlement/lib.cairo').write_text(contract())
    (folder/'settlement/cairo_project.toml').write_text(CONFIG)
    selected = policy(run.selected())
    (folder/'execute.rs').write_text(policy((driver.HERE/'execute.rs').read_text()))
    with patch.object(driver,'HERE',folder), patch.object(run,'selected',lambda:selected):
        return run.build(tree,folder,'A' if arm=='A' else 'B')


def exe(folder, arm):
    return folder/('run-A' if arm=='A' else 'run-B')


def counters(text, count, metered, is_gas_test=False):
    # Squashing still uses the GasBuiltin even with automatic withdrawals
    # disabled. In that mode the runner prints a sentinel minus the refund.
    rows=driver.counters(text,count,True)
    if not metered:
        cap=200000 if is_gas_test else 2**32-1
        for row in rows.values():
            refund=cap-row.pop('gas')
            assert refund>=0 and refund%4050==0, row
            row['refund']=refund
    return rows


def execute(tree, folder, arm, mode):
    def call(*args):
        return subprocess.check_output(args, cwd=tree, env=ENV, timeout=180, text=True)
    vm, statements = {}, {}
    metered = not mode.startswith('ungassed')
    fixtures = [('balances', 10, HERE/'balances.cairo'), ('guards',13, HERE/'guards.cairo')]
    if metered:
        fixtures.append(('settlement', 9, folder/'settlement', '--starknet'))
    for name,count,*args in fixtures:
        text = call(exe(folder,arm), mode, *args)
        statements[name] = int(re.match(r'statements (\d+)\n',text)[1])
        results = counters(text, count, metered)
        assert not vm.keys() & results.keys()
        vm.update(results)
    sample = dict(vm=vm, statements=statements)
    if mode in ('on','default'):
        tool = 'class-A' if arm=='A' else 'opted' if mode=='on' else 'class-B'
        sample['class'] = json.loads(call(folder/tool, 'settlement', folder/'settlement'))
    return sample


def controls(tree, folder, arm, rows):
    normal = tree/'target/release/cairo-test'
    controls = {}
    for mode in ('default','ungassed'):
        gas = mode == 'default'
        for name,count,path,flags in (
            ('balances',10,HERE/'balances.cairo',['-s']),
            ('guards',13,HERE/'guards.cairo',['-s']),
            ('settlement',9,folder/'settlement',['--starknet']),
            ('gas',3,HERE/'gas.cairo',['-s'])):
            if name=='settlement' and not gas:
                continue
            cmd = [normal,'--print-resource-usage',*flags,path]
            if not gas:
                cmd.insert(1,'--gas-disabled')
            text = subprocess.check_output(cmd,cwd=tree,env=ENV,timeout=180,text=True)
            raw = counters(text,count,gas,name=='gas')
            if name!='gas':
                assert {n:v for n,v in rows[mode]['vm'].items() if n.startswith(name+'::')}==raw
            controls[f'{mode}-{name}']=checksum(raw)
    for mode in MODES:
        proc = subprocess.run([exe(folder,arm),mode,HERE/'gas.cairo'], cwd=tree,
                               text=True,env=ENV,timeout=180,capture_output=True)
        if arm!='A' and mode.endswith('on'):
            assert proc.returncode and '3 failed' in proc.stderr, (proc.stdout,proc.stderr)
            for name in ('direct refund','callee refund','composed refund'):
                assert name in proc.stdout
        else:
            assert proc.returncode==0, (proc.stdout,proc.stderr)
            gas = not mode.startswith('ungassed')
            raw = counters(proc.stdout,3,gas,True)
            assert controls['default-gas' if gas else 'ungassed-gas']==checksum(raw)
        controls['meter-'+mode]=proc.stdout
    return controls


def trials(trees):
    revisions = pins(trees)
    with TemporaryDirectory(dir=WORK/'elisionrun') as tmp:
        root = Path(tmp)
        data = dict(machine=host(),revisions=revisions,sources=sources(),order=ORDER,
                    drivers={k:build(t,root/k,k) for k,t in trees.items()},samples={},hashes=[],controls={})
        for i,k in enumerate(ORDER):
            first=k not in data['samples']
            modes=MODES if first else ('default','on')
            rows=data['samples'].setdefault(k,{})
            for mode in modes:
                sample=execute(trees[k],root/k,k,mode)
                assert rows.setdefault(mode,sample)==sample
            if first:
                data['controls'][k]=controls(trees[k],root/k,k,rows)
            data['hashes'].append({n:checksum(rows[n]) for n in modes})
            print(i,k,','.join(modes),flush=True)
        assert revisions==pins(trees)
        return data


def suite(trees):
    revisions=pins(trees)
    with TemporaryDirectory(dir=WORK/'elisionrun') as tmp:
        root=Path(tmp)
        cases=root/'cases.cairo'
        cases.write_text(broad.examples.source())
        order=''.join(trees)+''.join(reversed(trees))
        assert order in ('ABBA','BCCB')
        data=dict(machine=host(),order=order,revisions=revisions,source=digest(cases),
                  drivers={k:build(t,root/k,k)['libraries'] for k,t in trees.items()},samples={},hashes=[])
        for i,k in enumerate(order):
            modes=('default','on') if k!='A' else ('default',)
            rows=data['samples'].setdefault(k,{})
            for mode in modes:
                obs=broad.sample(trees[k],exe(root/k,k),cases,mode)
                assert rows.setdefault(mode,obs)==obs
                print(i,k,mode,checksum(obs),flush=True)
            data['hashes'].append(checksum(rows))
        assert revisions==pins(trees)
        return data


if __name__=='__main__':
    assert __debug__
    [gate]=sys.argv[1:]
    assert gate in ('trials','suite-AB','suite-BC')
    out=HERE/(gate+'.json')
    assert not out.exists()
    arms='ABC' if gate=='trials' else gate[-2:]
    trees={k:WORK/'elisionrun'/TREES[k] for k in arms}
    data=(trials if gate=='trials' else suite)(trees)
    with out.open('x') as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write('\n')
