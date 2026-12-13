"""Capture named Sierra and exact CASM for the same five-function program."""
from pathlib import Path
import json
import re
import subprocess
import tempfile
from suite import BASE,INITIAL,FINAL,HOME,bench


def collect(write=False):
    report={}
    source=HOME.parent/"stream.cairo"
    with tempfile.TemporaryDirectory() as td:
        raw,named,casm=[Path(td)/("stream."+ext) for ext in ("raw","sierra","casm")]
        for arm,path in (("baseline",BASE),("pilot",INITIAL),("candidate",FINAL)):
            folder=bench.WORK/path
            cc,sc=(folder/"target/release"/f for f in ("cairo-compile","sierra-compile"))
            for cmd in ([cc,"-s",source,raw],[cc,"-s","-r",source,named],[sc,raw,casm]):
                subprocess.run(cmd,env=dict(bench.ENV,PRINT_CASM_BYTECODE_OFFSETS="1"),
                               cwd=folder,timeout=180,check=True)
            last=re.fullmatch(r"ret; // (\d+)",casm.read_text().splitlines()[-1])
            assert last
            report[arm]=dict(cc=bench.digest(cc),sc=bench.digest(sc),pin=bench.revision(folder),
                             source=bench.digest(source),sierra=bench.digest(named),
                             casm=bench.digest(casm),words=int(last[1])+1)
            print(arm,report[arm]["words"],flush=True)
            for f in named,casm:
                pin=(HOME.parent/("stream_after"+f.suffix) if arm=="baseline"
                     else HOME/("stream_"+arm+f.suffix))
                if write and arm!="baseline":
                    with pin.open("xb") as out:
                        out.write(f.read_bytes())
                else:
                    assert f.read_bytes()==pin.read_bytes()
    return report


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    result=collect(write=True)
    with (HOME/"sizes.json").open("x") as out:
        json.dump(result,out,sort_keys=True,indent=2)
        out.write("\n")
