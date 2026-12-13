"""Compile unchanged sources and inspect actual Sierra and CASM, with offsets for sizes."""
from pathlib import Path
import json
import re
import subprocess
import tempfile

from examples import HERE, bench

F = ("project", "projection", "packing", "formatting")
TREES = ("selection", "elisionrun/numerals")


def compile_all(write=False):
    result = {}
    with tempfile.TemporaryDirectory() as tmp:
        for tree in TREES:
            root = bench.WORK/tree
            tools = root/"target/release"
            name = root.name
            group = result[name] = dict(tools={tool:bench.digest(tools/tool)
                                               for tool in ("cairo-compile","sierra-compile")},
                                        pin=bench.revision(root),programs={})
            for code in F:
                src=HERE/(code+".cairo")
                raw,named,out=[Path(tmp)/s for s in ("raw","named","asm")]
                cc=tools/"cairo-compile"
                for cmd in ([cc,"-s",src,raw],[cc,"-s","-r",src,named],
                            [tools/"sierra-compile",raw,out]):
                    subprocess.run(cmd,cwd=root,env=dict(bench.ENV,PRINT_CASM_BYTECODE_OFFSETS="1"),
                                   check=True,timeout=120)
                sierra=named.read_text()
                casm=out.read_text()
                last = re.fullmatch(r"ret; // (\d+)",casm.splitlines()[-1])
                assert last
                group["programs"][code]=dict(source=bench.digest(src),sierra=bench.digest(named),
                                             casm_offsets=bench.digest(out),words=int(last[1])+1)
                if code=="packing":
                    for symbol in ("core::fmt::DebugByteSpan::fmt","core::byte_array::ByteSpanImpl::to_byte_array"):
                        decl,=[line for line in sierra.splitlines() if line.startswith(symbol)]
                        assert decl.startswith(symbol+("{" if name=="numerals" else "@F"))
                        if name=="numerals":
                            assert "([0]: RangeCheck, [1]: GasBuiltin) ->" in decl
                if code in ("project","projection"):
                    for ext,text in (("sierra",sierra),("casm",casm if code=="project" else re.sub(r" // \d+\n","\n",casm))):
                        dest = HERE/f"{name}_{code}.{ext}"
                        if write:
                            with dest.open("x") as file:
                                file.write(text)
                        else:
                            assert text==dest.read_text()
    return result


if __name__=="__main__":
    data=compile_all(write=True)
    with (HERE/"sizes.json").open("x") as file:
        json.dump(data,file,indent=2,sort_keys=True)
        file.write("\n")
