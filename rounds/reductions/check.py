"""Compare the same loop budget on the two release compiler revisions."""
from pathlib import Path
import hashlib
import json
import random
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"tail"))
import check as base
from measure import ENV, PROJECT, WORK, digest, host, parse, revision, verify
import core

PAIRS=[(a,b) for a in (8,16,32,64) for b in (16,32,64,128) if a<b]


def source():
    rng=random.Random(674166)
    code=[(HERE/"regression.cairo").read_text()]
    for a,b in PAIRS:
        m=(1<<a)-1
        limit=(1<<b)-1
        f=f"sum_{a}_{b}"
        code.append(f"""
#[inline(never)]
fn {f}(xs:Span<u{a}>,mut s:u{b})->u{b} {{
    for x in xs {{s+=(*x).into();}};
    s
}}
#[inline(never)]
fn stream_{a}_{b}(mut xs:Span<u{a}>,mut s:u{b})->u{b} {{
    while let Some(x)=xs.pop_front() {{ s+=(*x).into(); }};
    s
}}""")
        rows={f"count_{n}":(0,[rng.randint(0,m) for i in range(n)]) for n in (0,1,2,4,8,32,96)}
        rows.update(
            exactly=(limit-17*m,[m]*17),
            boundary=(limit-16*m,[0]+[m]*16),
            uncertain=(limit-16*m+1,[0]+[m-1]*16),
            tight=(limit-3,[0,1,2]+[0]*29),
            first=(limit,[1]+[0]*31),
            second=(limit-1,[1,1]+[0]*30),
            last=(limit-31,[1]*32),
            at_cutoff=(0,[m]*257 if a==8 else [0,m,0,m]),
        )
        for label,(initial,values) in rows.items():
            for mode in ("sum","stream"):
                total=initial+sum(values)
                prefix=0
                for x in values:
                    prefix+=x
                    if prefix+initial>limit:
                        break
                assert (prefix+initial>limit)==(total>limit)
                code.append("#[test]")
                call=f"{mode}_{a}_{b}(array!{values}.span(),{initial})"
                if total>limit:
                    code.append(f"#[should_panic(expected: ('u{b}_add Overflow',))]")
                    stmt=f"{call};"
                else:
                    stmt=f"assert!({call}=={total});"
                code.append(f"fn {mode}_{a}_{b}_{label}() {{ {stmt} }}")
    code.append("""
#[inline(never)]
fn split(a:Span<u32>,mut sum:u64) -> (u64,u64) {
    let mut odd=0_u64;
    for v in a {
        let x:u64=(*v).into();
        if x%2==0 { sum+=x; } else { odd+=x; }
    };
    (sum,odd)
}
#[test]
fn distinct() { assert!(split(array![1,8,3,2].span(),100)==(110,4)); }
#[inline(never)]
fn stop(xs:Span<u32>,mut s:u64)->u64{
    for x in xs { if *x==113 {break;} s+=(*x).into(); };
    s
}
#[test]
fn early_return() {assert!(stop(array![0,113,9].span(),0xffffffffffffffff)==0xffffffffffffffff);}
#[inline(never)]
fn observe(xs:Span<u32>,mut s:u64)->Array<u64>{
    let mut out=array![];
    for x in xs { s+=(*x).into(); out.append(s); };
    out
}
#[test]
fn observed() { assert!(observe(array![1,2,3].span(),5)==array![6,8,11]); }
""")
    return "\n".join(code)+"\n"


def main(path,kind):
    settings={"A":("tail","tailrun"),"B":("reductions","sumrun")}
    if kind=="control":
        settings["B"]=settings["A"]
    trees={k:WORK/v[0] for k,v in settings.items()}
    tools={k:WORK/v[1]/"driver" for k,v in settings.items()}
    def pins():
        return {a:dict(**revision(t),binary=digest(tools[a])) for a,t in trees.items()}
    data=dict(revisions=pins(),machine=host(),kind=kind,samples=[],driver=digest(HERE.parent/"tail/execute.rs"))
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        src=Path(tmp)/"cases.cairo"
        src.write_text(base.source() if kind=="ordinary" else source())
        data["source"]=digest(src)
        count=src.read_text().count("#[test]")
        cases=[("typed",count,[src])]
        if kind=="ordinary":
            cases.append(("starknet",87,[PROJECT,"--starknet"]))
        if kind=="core":
            cases=[("library",738,["corelib"])]
        for arm in "ABBA":
            sample=dict(arm=arm,vm={},statements={},budget=256)
            for label,n,args in cases:
                proc=subprocess.run([tools[arm],"256",*args],cwd=trees[arm],env=ENV,
                                    text=True,capture_output=True,timeout=420)
                if proc.returncode:
                    print(proc.stderr[-2000:],proc.stdout[-2000:])
                    raise ValueError((arm,label))
                values=core.counters(proc.stdout) if label=="library" else parse(proc.stdout,n)
                sample["vm"].update(values)
                sample["statements"][label]=int(proc.stdout.splitlines()[0].split()[1])
                print(arm,label,n,sample["statements"][label],flush=True)
            data["samples"].append(sample)
    assert pins()==data["revisions"]
    changes=verify(data)
    with path.open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write("\n")
    for row in changes:
        print(*row)


if __name__=="__main__":
    if sys.argv[2] not in ("control","ordinary","core","typed") or not __debug__:
        raise ValueError("Invalid run")
    main(Path(sys.argv[1]),sys.argv[2])
