"""Capture isolated identity endpoints and release policy controls."""
import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from run import HERE, WORK, ENV, MODES, deployed, digest, pins
sys.path.insert(0, str(HERE.parent / 'translation'))
import capture


def program(folder, tree, candidate):
    text = (HERE/'program.rs').read_text()
    if not candidate:
        a = text.index('    let options = if')
        text = text[:a] + text[text.index('    let mut db =', a):]
    src = folder / 'configured.rs'
    src.write_text(text)
    with patch.object(deployed, 'DRIVER', src):
        return deployed.link(tree, folder/'program')


def collect(tree, candidate):
    with TemporaryDirectory(dir=WORK/'elisionrun') as tmp:
        folder = Path(tmp)
        rev = pins({'compiler':tree})['compiler']
        libraries = program(folder, tree, candidate)
        with patch.object(capture, 'HERE', HERE):
            assembler = capture.link(tree, folder/'assemble')
        env = dict(ENV, PRINT_CASM_BYTECODE_OFFSETS='1')
        def run(*args):
            return subprocess.check_output(args, text=True, env=env, cwd=tree, timeout=120)
        out, controls = {}, {}
        cc,sc = [tree/'target/release'/cmd for cmd in ('cairo-compile','sierra-compile')]
        for name in ('views','trial'):
            src = HERE/(name+'.cairo')
            sierra, casm = folder/'raw.sierra', folder/'code.casm'
            for mode in (*MODES,'ungassed-rollback'):
                named = run(folder/'program', mode, 'named', src)
                key = name+'-'+mode
                sierra.write_text(named)
                controls[key] = digest(sierra)
                if mode == 'default':
                    run(cc,'-s','-r',src,sierra)
                    assert sierra.read_text() == named
                if mode not in ('default','ungassed','on'):
                    continue
                sierra.write_text(run(folder/'program', mode, 'raw', src))
                entry = dict(raw_sierra=digest(sierra), named=named)
                if name == 'views':
                    entries, bytecode, hints, text = run(folder/'assemble', sierra, mode).split('\n',3)
                    if mode != 'ungassed':
                        run(sc, sierra, casm)
                        assert text == casm.read_text()
                    entry.update(entries=json.loads(entries),words=json.loads(bytecode),hints=hints,casm=text)
                out[key] = entry
        assert rev==pins({'compiler':tree})['compiler']
        return dict(revision=rev, compiler=libraries, assembler=assembler,
                    cc=digest(cc),sc=digest(sc),controls=controls,artifacts=out)


if __name__=='__main__':
    assert __debug__
    tree,arm,out=sys.argv[1:]
    row=collect(WORK/'elisionrun'/tree,arm=='B')
    with Path(out).open('x') as f:
        json.dump(row,f,sort_keys=True,indent=2)
        f.write('\n')
