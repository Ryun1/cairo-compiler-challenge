"""Paired filtered reductions with independent value and panic oracles."""
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"language"))
import examples
from measure import ENV,PROJECT,WORK,host,digest,revision,verify,parse
import core

ROOT=WORK/"elisionrun"
PAIRS=[(8,16),(16,64),(32,64),(64,128)]


def program(a,b):
    return f"""
#[derive(Copy,Drop,Serde)]
struct Invoice{a} {{ department: u32, amount: u{a}, paid: bool }}
#[inline(never)]
pub fn bill{a}(mut data:Span<felt252>,mut total:u{b})->u{b} {{
    while !data.is_empty() {{
        let row:Invoice{a}=Serde::deserialize(ref data).expect('malformed');
        if row.paid {{ total+=row.amount.into(); }};
    }};
    total
}}
"""


def source():
    rng=random.Random(638462)
    lines=[]
    for a,b in PAIRS:
        lines.append(program(a,b))
        max_amount=2**a-1
        limit=2**b-1
        def test(name,seed,cells):
            error=None
            total=seed
            for i in range(0,len(cells),3):
                if i+3>len(cells) or cells[i]>=2**32 or cells[i+1]>max_amount:
                    error="malformed"
                    break
                if cells[i+2]:
                    total+=cells[i+1]
                    if total>limit:
                        error=f"u{b}_add Overflow"
                        break
            call=f"bill{a}(array!{cells}.span(),{seed})"
            if error:
                attr=f"#[should_panic(expected: ('{error}',))]"
                body=call
            else:
                attr=""
                body=f"assert!({call}=={total})"
            lines.append(f"#[test]\n{attr}\nfn {name}_{a}() {{ {body}; }}")
        for n in (0,1,8,32,96):
            for mode in ("all","mixed","none"):
                records=[]
                for i in range(n):
                    flag={"all":1,"mixed":rng.choice([0,0,1,2,2**250]),"none":0}[mode]
                    records.extend([rng.randrange(2**32),rng.randrange(2**a),flag])
                test(mode+"_"+str(n),0,records)
        for n in (1,8,32):
            raw=[2**32-1,max_amount,1]*n
            bound=limit-len(raw)*max_amount
            assert bound>=0
            test(f"guard_{n}",bound,raw)
            test(f"uncertain_{n}",bound+1,raw)
            test(f"exact_{n}",limit-n*max_amount,raw)
            test(f"overflow_{n}",limit-n*max_amount+1,raw)
        for j,tail in enumerate(([1],[1,1],[2**32,1,1],[0,2**a,1],[0,2**250,0])):
            test("early_bad_"+str(j),0,tail)
            test("late_bad_"+str(j),0,[1,2,1]*16+tail)
        test("bad_then_overflow",limit,[0,2**a,0,0,1,1])
        test("overflow_then_bad",limit,[0,1,1,0,2**a,0])
        test("skips_then_overflow",limit,[1,2,0]*31+[0,1,1])
        test("ignore_large",limit,[0,max_amount,0]*32)
        test("near_headroom",limit-2,[0,1,1,0,1,1]+[2,0,1]*32)
    lines.append((HERE/"controls.cairo").read_text())
    return "\n".join(lines)+"\n"


def run(path,kind):
    if kind not in ("core","broad","control","filtered","default","small"):
        raise ValueError("Unknown case set")
    budget={"default":0,"small":16}.get(kind,256)
    settings={"A":("decoding","before"),"B":("conditional","after")}
    if kind=="control":
        settings["B"]=settings["A"]
    def pins():
        return {a:dict(**revision(ROOT/tree),binary=digest(ROOT/"c"/tool)) for a,(tree,tool) in settings.items()}
    data=dict(machine=host(),revisions=pins(),driver=digest(HERE.parent/"tail/execute.rs"),kind=kind,samples=[])
    with tempfile.TemporaryDirectory(dir=ROOT/"c") as tmp:
        src=Path(tmp)/"cases.cairo"
        src.write_text((examples.source if kind=="broad" else source)())
        runs=[("cases",src.read_text().count("#[test]"),[src])]
        if kind=="broad":
            runs.append(("application",87,[PROJECT,"--starknet"]))
        if kind=="core":
            runs=[("core",738,["corelib"])]
        else:
            data["source"]=digest(src)
        for a in "ABBA":
            tree,tool=settings[a]
            sample=dict(arm=a,budget=budget,vm={},statements={})
            for label,n,args in runs:
                p=subprocess.run([ROOT/"c"/tool,str(budget),*args],cwd=ROOT/tree,env=ENV,
                                 text=True,capture_output=True,timeout=600)
                if p.returncode:
                    print(p.stderr[-1500:],p.stdout[-1500:])
                    raise ValueError((label,a))
                values=core.counters(p.stdout) if kind=="core" else parse(p.stdout,n)
                sample["vm"].update(values)
                sample["statements"][label]=int(p.stdout.splitlines()[0].split()[1])
                print(a,n,sample["statements"][label],flush=True)
            data["samples"].append(sample)
    assert pins()==data["revisions"]
    changes=verify(data)
    with path.open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")
    for row in changes:
        print(*row)


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable Python assertions")
    run(Path(sys.argv[1]),sys.argv[2])
