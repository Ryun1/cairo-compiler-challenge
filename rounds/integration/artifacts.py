"""Independently regenerate Sierra and CASM for each compiler snapshot and compare."""
from pathlib import Path
import json
import re
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
from measure import ENV, WORK, digest, revision
from link import link

STARKNET=Path("crates/cairo-lang-starknet")
FIXTURES=STARKNET/"test_data"
MODIFIED={"libfuncs_coverage::libfuncs_coverage","max_entrypoint::max_entrypoint_contract"}
STAGES=("previous","divfusion","matshare","enumjoin","indexguards","outputs","cohort","nonzero","pricing")


def compare(src,actual,stem):
    def load(folder,suffix):
        return json.loads((folder/(stem+suffix)).read_text())
    def files(folder):
        return {s:digest(folder/(stem+s)) for s in (".sierra",".contract_class.json",".compiled_contract_class.json")
                if (folder/(stem+s)).exists()}
    def ops(folder):
        return set(re.findall(r"^libfunc (\w+)",(folder/(stem+".sierra")).read_text(),re.M))
    a,b=[load(root,".contract_class.json") for root in (src,actual)]
    casm=load(actual,".compiled_contract_class.json")
    if a["abi"]!=b["abi"] or a["entry_points_by_type"]!=b["entry_points_by_type"]:
        raise ValueError("ABI or entry changed "+stem)
    if (src/(stem+".compiled_contract_class.json")).exists():
        before=load(src,".compiled_contract_class.json")
        def entries(contract):
            return {k:[(r["selector"],r["builtins"]) for r in v] for k,v in contract["entry_points_by_type"].items()}
        if entries(before)!=entries(casm):
            raise ValueError("Changed selector or builtin signature "+stem)
    old,new=files(src),files(actual)
    return dict(stored=old,compiled=new,changed=[s for s,h in old.items() if new[s]!=h],
                lost=sorted(ops(src)-ops(actual)),gained=sorted(ops(actual)-ops(src)),
                sierra=len(b["sierra_program"]),words=len(casm["bytecode"]),hints=len(casm["hints"]))


def check(data):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    assert data["source"]==digest(HERE/"artifacts.rs")
    stages=data["stages"]
    assert set(stages)==set(STAGES)
    final=stages["cohort"]["rows"]
    assert len(final)==20
    assert {n for n,r in final.items() if r["changed"]}==MODIFIED
    for name,r in final.items():
        assert not r["lost"] and not r["gained"]
        if name not in MODIFIED:
            continue
        assert len(r["changed"])==3
        assert not stages["divfusion"]["rows"][name]["changed"]
        for stage in STAGES[3:]:
            assert stages[stage]["rows"][name]==r
        print(name,[(t,stages[t]["rows"][name]["words"]) for t in STAGES])


def collect():
    data=dict(source=digest(HERE/"artifacts.rs"),stages={})
    for stage in STAGES:
        tree=WORK/stage
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            root=Path(tmp)
            names=sorted(MODIFIED)
            if stage=="cohort":
                names=re.findall(r'#\[test_case\("([^"]+)"\)\]',(tree/STARKNET/"src/compile_test.rs").read_text())
            driver=root/"driver"
            link(tree,driver,HERE/"artifacts.rs")
            output=subprocess.check_output([driver,root,*names],cwd=tree,text=True,env=ENV)
            hashes=dict(line.split() for line in output.splitlines())
            rows={}
            for n in names:
                rows[n]=compare(WORK/"cohort"/FIXTURES,root,n.replace("::","__"))
                rows[n]["hash"]=hashes[n]
            data["stages"][stage]=dict(revision=revision(tree),rows=rows)
    check(data)
    return data


if __name__=="__main__":
    if len(sys.argv)==1:
        check(json.loads((HERE/"artifacts.json").read_text()))
    else:
        data=collect()
        with Path(sys.argv[1]).open("x") as f:
            json.dump(data,f,indent=2,sort_keys=True)
            f.write("\n")
