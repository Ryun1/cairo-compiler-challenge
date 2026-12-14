"""Reuse the exact paired projects in mixedmul, tracking all three releases."""
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"mixedmul"))
import fixtures
import contract
import vault
import oz
from measure import ENV,WORK,digest,host,parse,revision,verify

TREES=dict(A="pricescales",B="mixedmul",C="guardedmul")
ORDER="ABCCBA"


def run():
    def pins():
        return {a:dict(**revision(WORK/t),binary=digest(WORK/t/"target/release/cairo-test"),
                       driver=digest(WORK/(t+"-classes"))) for a,t in TREES.items()}
    record=dict(sources=contract.inputs()|dict(apps=digest(HERE/"apps.py"),tests=oz.TEST_SHA,
                                            runner=digest(oz.HERE/"oz.py")),
                revisions=pins(),machine=host(),runs=[])
    with vault.project() as root,oz.project() as tests:
        for _ in range(2):
            for name in ORDER:
                tree=WORK/TREES[name]
                def capture(*args):
                    return subprocess.check_output(args,env=ENV,cwd=tree,timeout=240,text=True)
                info=json.loads(capture(WORK/(tree.name+"-classes"),"vault",root))
                output=capture(tree/"target/release/cairo-test","--print-resource-usage","--starknet",root)
                snapshot=dict(contract=info,vm=parse(output,len(vault.CASES)))
                record["runs"].append(dict(arm=name,vault=snapshot,oz=oz.trial(tree.name,tests)))
    assert pins()==record["revisions"]
    review(record)
    return record


def pair(record,key,control):
    left,right=(dict(record["runs"][i][key],arm=name)
                for i,name in [(control,"A"),(2,"B")])
    return dict(samples=[left,right,right,left])


def review(record):
    assert record["sources"]==contract.inputs()|dict(apps=digest(HERE/"apps.py"),tests=oz.TEST_SHA,
                                            runner=digest(oz.HERE/"oz.py"))
    rows=record["runs"]
    assert "".join(row["arm"] for row in rows)==ORDER*2
    assert rows[:3]==rows[3:6][::-1]==rows[6:9]==rows[9:][::-1]
    for label,file in (("oz","upstream"),("vault","vault")):
        old=json.loads((oz.HERE/(file+".json")).read_text())
        for i in range(2):
            assert old["trials"][1]["samples"][i]==dict(rows[i][label],arm=ORDER[i])
    assert rows[2]["oz"]["warnings"]==oz.WARNINGS
    for j in (1,0):
        for label in ("oz","vault"):
            changes=verify(pair(record,label,j))
            print(ORDER[j],"to C",label,len(changes),"changed fields")
    for row in rows[:3]:
        cls=row["vault"]["contract"]
        assert cls["unsupported"] is None and cls["abi"]==rows[0]["vault"]["contract"]["abi"]
        def selectors(c):
            return {k:[entry["selector"] for entry in v] for k,v in c["entries"].items()}
        assert selectors(cls)==selectors(rows[0]["vault"]["contract"])
        print(row["arm"],cls["bytecode"],cls["sierra"],cls["compiled_hash"])
        for stats in row["vault"]["vm"].values():
            assert stats["syscall.LibraryCall"]==3 and stats["syscall.StorageWrite"]==4
            assert stats["syscall.StorageRead"]==6


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    record=run()
    with Path(sys.argv[1]).open("x") as f:
        json.dump(record,f,sort_keys=True,indent=2)
        f.write("\n")
