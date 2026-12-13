"""Emit independent programs with named Sierra and disassembly offsets."""
from pathlib import Path
import json
import re
import subprocess
import tempfile

from cases import HERE,bench

TREES={"before":"commerce","after":"elisionrun/serde-fields"}


def source(name):
    parts=("actions","invoices","settlement") if name=="settlement" else (name,)
    return "\n".join((HERE/(n+".cairo")).read_text() for n in parts)


def compile_all(write=False,trees=TREES):
    data={}
    with tempfile.TemporaryDirectory() as tmp:
        for arm,tree in trees.items():
            root=bench.WORK/tree
            cc,sc=[root/"target/release"/n for n in ("cairo-compile","sierra-compile")]
            report=data[arm]=dict(pin=bench.revision(root),cc=bench.digest(cc),sc=bench.digest(sc))
            for name in ("actions","invoices","settlement"):
                path=Path(tmp)/(name+".cairo")
                path.write_text(source(name))
                named,raw,casm=[path.with_suffix(ext) for ext in (".sierra",".raw",".casm")]
                for cmd in ([cc,"-s",path,raw],[cc,"-s","-r",path,named],[sc,raw,casm]):
                    subprocess.run(cmd,cwd=root,env=dict(bench.ENV,PRINT_CASM_BYTECODE_OFFSETS="1"),
                                   check=True,timeout=120)
                s=named.read_text()
                end=re.fullmatch(r"ret; // (\d+)",casm.read_text().splitlines()[-1])
                assert end
                report[name]=dict(source=bench.digest(path),sierra=bench.digest(named),
                                  casm=bench.digest(casm),words=int(end[1])+1,
                                  pops=s.count("\narray_snapshot_pop_front<felt252>("),
                                  calls=len(re.findall(r"^function_call<user@.*Serde::deserialize>",s,re.M)))
                if name!="settlement":
                    for artifact in (named,casm):
                        saved=HERE/f"{name}_{arm}{artifact.suffix}"
                        if write:
                            with saved.open("xb") as out:
                                out.write(artifact.read_bytes())
                        else:
                            assert saved.read_bytes()==artifact.read_bytes()
    return data


if __name__=="__main__":
    data=compile_all(True)
    with (HERE/"sizes.json").open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")
