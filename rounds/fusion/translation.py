"""Match full CASM for 32 emitted functions and prove their checked arithmetic."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from bench_fusion import HERE, WIDTHS, LENGTHS, fixture, name
from measure import ENV, WORK, digest, revision

CASES=[(op,w,n) for op in ("add","sub") for w in WIDTHS for n in LENGTHS]


def inputs():
    return {n:digest(HERE/n) for n in ("Fusion.lean","Emit.lean","bench_fusion.py","translation.py")}


def check(rows):
    assert set(rows)=={name(*case) for case in CASES}
    prefix="\n".join((HERE/f).read_text() for f in ("Fusion.lean","Emit.lean"))
    def eq(op,w,n,code):
        flag="true" if op=="add" else "false"
        return f"example : Fusion.render {flag} {w} {n} = {json.dumps(code)} := by decide +kernel\n"
    body=""
    for op,w,n in CASES:
        body+=eq(op,w,n,rows[name(op,w,n)])
        body+=f"example : ({n}+1)*(2^{w}-1) < Fusion.R := by decide +kernel\n"
    with tempfile.TemporaryDirectory() as d:
        file=Path(d)/"Check.lean"
        def run(s):
            file.write_text(prefix+"\n"+s)
            return subprocess.run(["lean","-DwarningAsError=true",file],text=True,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
        ok=run(body)
        if ok.returncode or "sorryAx" in ok.stdout or "Fusion.difference_program" not in ok.stdout:
            raise ValueError(ok.stdout[:1200])
        bad=""
        for op,i,a,b in [("add",0,"-6","-5"),("add",5,"4294967296","4294967297"),
                         ("sub",7,"13","12"),("sub",8,"-2","-1"),("add",22,"748279","748278")]:
            lines=rows[name(op,32,3)].copy()
            assert a in lines[i],lines[i]
            lines[i]=lines[i].replace(a,b)
            bad+=eq(op,32,3,lines)
        fail=run(bad)
        assert fail.returncode and fail.stdout.count("Tactic `decide` proved that the proposition")==5,fail.stdout[:900]
        return ok.stdout


def main(out):
    tree=WORK/"fusion"
    def pins():
        return dict(**revision(tree),tools={n:digest(tree/"target/release"/n) for n in ("cairo-compile","sierra-compile")})
    result=dict(compiler=pins(),local=inputs(),programs={})
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root=Path(d)
        for case in CASES:
            f=root/(name(*case)+".cairo")
            f.write_text(fixture(*case))
            si,ca=root/"out.sierra",root/"out.casm"
            for args in [["cairo-compile","-s",f,si],["sierra-compile",si,ca]]:
                subprocess.run([tree/"target/release"/args[0],*args[1:]],cwd=tree,env=ENV,check=True,timeout=120)
            result["programs"][name(*case)]=ca.read_text().splitlines()
    result["proof"]=check(result["programs"])
    assert pins()==result["compiler"] and result["local"]==inputs()
    with out.open("x") as f:
        json.dump(result,f,indent=2,sort_keys=True)
        f.write("\n")


if __name__=="__main__":
    main(Path(sys.argv[1]))
