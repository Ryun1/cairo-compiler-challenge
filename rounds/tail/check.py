"""Run arithmetic, panic, ordinary language, Starknet and library gates at two budgets."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"language"))
import examples
import core
from measure import ENV, WORK, PROJECT, digest, host, parse, revision, verify


def source():
    data=[i%17 for i in range(2048)]
    code=[examples.source(),"""
#[inline(never)]
fn balanced(xs:Span<u64>, mut sum:u64) -> (u64,u64) {
    let mut last=0_u64;
    for x in xs { sum+=*x; last=*x; };
    (sum,last)
}
#[inline(never)]
fn bounded(xs:Span<u32>, mut sum:u32) -> Array<u32> {
    let mut out=array![];
    for x in xs {
        if *x == 23 { break; }
        sum+=*x;
        out.append(sum);
    };
    out
}
#[test]
fn early_exit() {
    assert!(bounded(array![3,4,23,0xffffffff].span(),11)==array![14,18]);
}
#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn early_overflow() {
    bounded(array![3,23,0xffffffff].span(),0xffffffff);
}
#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn late_overflow() {
    bounded(array![3,4,9,0xffffffff,23].span(),5);
}
#[test]
#[should_panic(expected: ('u64_add Overflow',))]
fn late_two_slots() { balanced(array![0,1,2,3,4].span(),0xfffffffffffffff8); }
"""]
    for n in (0,1,2,3,7,16,255,2048):
        values=data[:n]
        code.append(f"""#[test]
fn distinct_{n}() {{
    assert!(balanced(array!{values}.span(),31)==({31+sum(values)},{values[-1] if values else 0}));
}}""")
    return "\n".join(code)+"\n"


def bench(out,control,library):
    driver=WORK/"tailrun/driver"
    tree=WORK/"tail"
    def pins():
        return dict(**revision(tree),driver=digest(driver),source=digest(HERE/"execute.rs"))
    meta=pins()
    samples=[]
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        f=Path(tmp)/"cases.cairo"
        f.write_text(source())
        cases=[("examples",source().count("#[test]"),[f])]
        if not control:
            cases.append(("app",87,[PROJECT,"--starknet"]))
        if library:
            cases=[("core",738,["corelib"])]
        for arm in "ABBA":
            vm={}
            lengths={}
            budget=0 if arm=="A" or control else 256
            for key,count,argv in cases:
                result=subprocess.check_output([driver,str(budget),*argv],text=True,cwd=tree,env=ENV,timeout=360)
                lengths[key]=int(result.splitlines()[0].split()[1])
                values=core.counters(result) if key=="core" else parse(result,count)
                if vm.keys()&values.keys():
                    raise ValueError("Duplicate test")
                vm.update(values)
                print(arm,key,count,lengths[key],flush=True)
            samples.append(dict(arm=arm,vm=vm,budget=budget,statements=lengths))
    if pins()!=meta:
        raise ValueError("Changed compiler")
    data=dict(machine=host(),source=hashlib.sha256(source().encode()).hexdigest(),revision=meta,samples=samples)
    changes=verify(data)
    with out.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")
    for change in changes:
        print(*change)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--control",action="store_true")
    p.add_argument("--library",action="store_true")
    args=p.parse_args()
    bench(args.output,args.control,args.library)
