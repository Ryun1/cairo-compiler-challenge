"""Cross-compile probe bodies with target rollback and retain exact words."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import matrix
from score import HERE, WORK, ENV, digest, pins, deployed
import emit

ALLOW=('array_snapshot_multi_pop_front','unbox','struct_deconstruct','box_forward_snapshot')


def program(folder,tree):
    text=(emit.HERE/'program.rs').read_text()
    a=text.index('    assert!(matches!(')
    b=text.index('    let inputs =',a)
    text=text[:a]+'''    let options = Optimizations::enabled_with_default_movable_functions(InliningStrategy::Default);
    let mut db = RootDatabase::builder().detect_corelib().with_optimizations(options).build().unwrap();
    if mode != "default" {
        OptimizationTarget::from_allowed(|id| id != mode).install(&mut db);
    }
'''+text[b:]
    text=text.replace('config::{LoopMetering, Optimizations}','config::Optimizations')
    file=folder/'policy.rs'
    file.write_text(text)
    with patch.object(deployed,'DRIVER',file):
        return deployed.link(tree,folder/'policy')


def collect(tree):
    rev=pins({'tool':tree})['tool']
    with TemporaryDirectory(dir=WORK/'elisionrun') as tmp:
        folder=Path(tmp)
        libraries=program(folder,tree)
        with patch.object(emit.capture,'HERE',emit.HERE):
            assembler=emit.capture.link(tree,folder/'assemble')
        env=dict(ENV,PRINT_CASM_BYTECODE_OFFSETS='1')
        def call(*args):
            return subprocess.check_output(args,cwd=tree,env=env,text=True,timeout=180)
        cc,sc=[tree/'target/release'/cmd for cmd in ('cairo-compile','sierra-compile')]
        out={}
        for name,code in [('trial',(HERE/'trial.cairo').read_text()),('frames',matrix.frames())]:
            path=folder/(name+'.cairo')
            path.write_text(code)
            file=folder/'raw.sierra'
            casm=folder/'code.casm'
            named=call(folder/'policy','default','named',path)
            call(cc,'-s','-r',path,file)
            assert file.read_text()==named
            rollback={}
            for denied in ALLOW:
                file.write_text(call(folder/'policy',denied,'named',path))
                rollback[denied]=digest(file)
            call(cc,'-s',path,file)
            entries,words,hints,text=call(folder/'assemble',file,'metered').split('\n',3)
            call(sc,file,casm)
            assert text==casm.read_text()
            out[name]=dict(source=digest(path),raw=digest(file),named=named,rollback=rollback,
                           entries=json.loads(entries),words=json.loads(words),hints=hints,casm=text)
        assert rev==pins({'tool':tree})['tool']
        return dict(revision=rev,libraries=libraries,assembler=assembler,
                    compiler=digest(cc),backend=digest(sc),artifacts=out)


if __name__=='__main__':
    assert __debug__
    name,out=sys.argv[1:]
    path=Path(out)
    assert not path.exists()
    data=collect(WORK/'elisionrun'/name)
    with path.open('x') as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write('\n')
