"""Compare the same release frontend with zero and positive loop budget."""
from pathlib import Path
import json
import re
import subprocess
import tempfile

from cases import HERE, ROOT, PAIRS, digest, revision, program, ENV


def emit(write=False):
    compiler=ROOT/"conditional"
    frontend=ROOT/"c/frontend"
    assembler=compiler/"target/release/sierra-compile"
    tools=dict(pin=revision(compiler),frontend=digest(frontend),assembler=digest(assembler),
               source=digest(HERE.parent/"tailproof/frontend.rs"))
    with tempfile.TemporaryDirectory(dir=ROOT/"c") as tmp:
        for a,b in PAIRS:
            path=Path(tmp)/f"bill{a}.cairo"
            path.write_text(program(a,b))
            pair=tools[str(a)]=dict(source=digest(path))
            for budget in (0,256):
                sierra=path.with_suffix(".sierra")
                casm=path.with_suffix(".casm")
                data=subprocess.check_output([frontend,str(budget),path],env=ENV,cwd=compiler,timeout=100)
                sierra.write_bytes(data)
                subprocess.run([assembler,sierra,casm],env=dict(ENV,PRINT_CASM_BYTECODE_OFFSETS="1"),
                               cwd=compiler,timeout=100,check=True)
                m=re.fullmatch(r"ret; // (\d+)",casm.read_text().splitlines()[-1])
                assert m
                pair[str(budget)]=dict(sierra=digest(sierra),casm=digest(casm),words=int(m[1])+1)
                if a==64:
                    for file in (sierra,casm):
                        record=HERE/("budget"+str(budget)+file.suffix)
                        if write:
                            with record.open("xb") as out:
                                out.write(file.read_bytes())
                        else:
                            assert record.read_bytes()==file.read_bytes()
    return tools


if __name__=="__main__":
    report=emit(True)
    with (HERE/"sizes.json").open("x") as out:
        json.dump(report,out,sort_keys=True,indent=2)
        out.write("\n")
