"""ABBA for bounded grouping, raw execution and emitted program size."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"tail"))
import check as base
from measure import PROJECT, ENV, WORK, verify, digest, revision, host, parse
import core


def source():
    parts = [base.source(), (HERE/"orders.cairo").read_text()]
    for n in [0,1,2,3,4,5,6,7,8,9,15,16,17,31,32,33,127]:
        rows=[((i*71)%257, (i*19)%73) for i in range(n)]
        total=sum(x*y for x,y in rows)
        vals=",".join(f"Line {{ units:{x}, price:{y} }}" for x,y in rows)
        parts.append(f"""#[test]
fn basket_{n}() {{
    let entries=array![{vals}];
    assert!(total(entries.span(), 0) == {total});
    assert!(explicit(entries.span(), 0) == {total});
}}""")
        if n<=9:
            parts.append(f"""#[test]
fn break_{n}() {{
    let entries=array![{vals}{',' if n else ''}Line {{units:999,price:0}},Line {{units:998,price:0}}];
    assert!(total(entries.span(), 0)=={total});
}}
#[test]
#[should_panic(expected: ('rejected',))]
fn panic_{n}() {{
    let entries=array![{vals}{',' if n else ''}Line {{units:998,price:0}},Line {{units:999,price:0}}];
    total(entries.span(), 0);
}}""")
    return "\n".join(parts)+"\n"


def main(out,group,mode):
    tree=WORK/"batching"
    binary=WORK/"batchrun/driver"
    def pin():
        return dict(**revision(tree),driver=digest(binary),adapter=digest(HERE/"execute.rs"))
    data=dict(machine=host(),revision=pin(),mode=mode,group=group,samples=[])
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        file=Path(tmp)/"cases.cairo"
        file.write_text(source())
        data["source"]=digest(file)
        jobs=[("collections",source().count("#[test]"),[file])]
        if mode=="library":
            jobs=[("core",738,["corelib"])]
        elif mode=="applications":
            jobs.append(("starknet",87,[PROJECT,"--starknet"]))
        elif mode!="collections":
            raise ValueError(mode)
        for arm in "ABBA":
            level=1 if arm=="A" else group
            row=dict(arm=arm,level=level,vm={},statements={})
            for label,count,args in jobs:
                proc=subprocess.run([binary,str(level),*args],cwd=tree,env=ENV,
                                    text=True,capture_output=True,timeout=600)
                if proc.returncode:
                    raise ValueError((arm,label,proc.stdout[-1500:],proc.stderr[-1500:]))
                vm=core.counters(proc.stdout) if label=="core" else parse(proc.stdout,count)
                if vm.keys()&row["vm"].keys():
                    raise ValueError("Duplicate entry")
                row["statements"][label]=int(proc.stdout.splitlines()[0].split()[1])
                row["vm"].update(vm)
                print(arm,level,label,count,row["statements"][label],flush=True)
            data["samples"].append(row)
    if data["revision"]!=pin():
        raise ValueError("Changed build")
    changes=verify(data)
    with out.open("x") as fp:
        json.dump(data,fp,sort_keys=True,indent=2)
        fp.write("\n")
    for change in changes:
        print(*change)


if __name__=="__main__":
    main(Path(sys.argv[1]),int(sys.argv[2]),sys.argv[3])
