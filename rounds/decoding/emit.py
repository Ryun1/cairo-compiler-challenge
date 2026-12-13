"""Re-emit uninstrumented functions with bytecode offsets and named Sierra."""
import json
from pathlib import Path
import re
import subprocess
import tempfile

from cases import HERE, bench

TREES = {"before":"pipeline", "after":"elisionrun/decoding"}


def records():
    source = (HERE.parent/"language/workloads.cairo").read_text()
    first = source.index("#[derive(Copy, Drop, Serde)]")
    begin = source.index("#[inline(never)]\nfn records",first)
    start = source.index("fn records",begin)
    return (source[:source.index("#[inline(never)]")] + source[first:begin] + "pub "
            + source[start:source.index("\n}",start)+2] + "\n")


def programs(write=False):
    report = {}
    with tempfile.TemporaryDirectory() as tmp:
        for arm, tree in TREES.items():
            root = bench.WORK/tree
            tools = root/"target/release"
            cc,sc = [tools/n for n in ("cairo-compile","sierra-compile")]
            out = report[arm] = dict(pin=bench.revision(root), cc=bench.digest(cc), sc=bench.digest(sc))
            for name in ("records","payments","cursor"):
                src=Path(tmp)/(name+".cairo")
                src.write_text(records() if name=="records" else (HERE/src.name).read_text())
                raw, named, asm = [Path(tmp)/n for n in ("raw","named","asm")]
                for cmd in ([cc,"-s",src,raw],[cc,"-s","-r",src,named],[sc, raw,asm]):
                    subprocess.run(cmd,cwd=root,env=dict(bench.ENV,PRINT_CASM_BYTECODE_OFFSETS="1"),
                                   timeout=120,check=True)
                code=named.read_text()
                casm=asm.read_text()
                end=re.fullmatch(r"ret; // (\d+)",casm.splitlines()[-1])
                assert end
                out[name]=dict(source=bench.digest(src), sierra=bench.digest(named),
                               casm=bench.digest(asm), words=int(end[1])+1,
                               pops=code.count("\narray_snapshot_pop_front<felt252>("),
                               decoders=len(re.findall(r"^function_call<user@.*Serde::deserialize>",code,re.M)))
                if name=="records":
                    for ext,text in (("sierra",code),("casm",casm)):
                        path=HERE/f"{arm}.{ext}"
                        if write:
                            with path.open("x") as file:
                                file.write(text)
                        else:
                            assert path.read_text()==text
                if name=="cursor":
                    assert "cursor::cursor::retained@" in code
    return report


if __name__=="__main__":
    data=programs(True)
    with (HERE/"sizes.json").open("x") as out:
        json.dump(data, out, indent=2,sort_keys=True)
        out.write("\n")
