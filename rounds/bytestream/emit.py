"""Pin standalone programs and emit offsets for independent replay."""
from pathlib import Path
import json
import re
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/"flow"))
from measure import WORK,digest,revision,ENV


def collect(home=ROOT,candidate="bytestream",files=("queued","checksum"),write=False):
    report={}
    trees={"before":WORK/"spectrum","after":WORK/"elisionrun"/candidate}
    with tempfile.TemporaryDirectory() as t:
        for arm,folder in trees.items():
            cc,sc=(folder/"target/release"/f for f in ("cairo-compile","sierra-compile"))
            bundle=report[arm]=dict(cc=digest(cc),sc=digest(sc),pin=revision(folder))
            for name in files:
                source=home/(name+".cairo")
                raw,named,casm=[Path(t)/(name+ext) for ext in (".raw",".sierra",".casm")]
                for cmd in ([cc,"-s",source,raw],[cc,"-s","-r",source,named],[sc,raw,casm]):
                    subprocess.run(cmd,env=dict(ENV,PRINT_CASM_BYTECODE_OFFSETS="1"),
                                   cwd=folder,timeout=180,check=True)
                last=re.fullmatch(r"ret; // (\d+)",casm.read_text().splitlines()[-1])
                if not last:
                    raise ValueError(casm.read_text()[-200:])
                bundle[name]=dict(source=digest(source),sierra=digest(named),
                                  casm=digest(casm),words=int(last[1])+1)
                print(arm,name,bundle[name]["words"],flush=True)
                for f in (named,casm):
                    pin=home/f"{name}_{arm}{f.suffix}"
                    if write:
                        with pin.open("xb") as out:
                            out.write(f.read_bytes())
                    else:
                        assert f.read_bytes()==pin.read_bytes()
    return report


def corelib(write=False):
    return collect(ROOT.parent/"bytechunks","bytechunks",("stream",),write)


if __name__=="__main__":
    for home,call in ((ROOT,collect),(ROOT.parent/"bytechunks",corelib)):
        result=call(write=True)
        with (home/"sizes.json").open("x") as out:
            json.dump(result,out,sort_keys=True,indent=2)
            out.write("\n")
