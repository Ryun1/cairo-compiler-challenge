"""Exercise private return layouts on independent vectors and observable effects."""
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"induction"))
import bench
from measure import ENV, WORK, digest, host, revision

NAMES = ("direct","choice","chain","effects","shared","partial","full","unknown")


def source():
    parts = ["#[inline(never)]\n"+(HERE/(name+".cairo")).read_text() for name in NAMES]
    parts.append("""
#[inline(never)]
fn sometimes(x:u8, yes:bool) -> u64 {
    if !yes { panic_with_felt252('blocked'); }
    x.into()
}
#[inline(never)]
fn guarded(x:u8, yes:bool) -> u16 {
    sometimes(x,yes).try_into().unwrap()
}
#[inline(never)]
fn risky(x:u8, yes:bool) -> u64 {
    if yes { return x.into(); }
    0xffffffffffffffff
}
#[inline(never)]
fn ceiling(x:u8, yes:bool) -> u64 {
    risky(x,yes) + 1
}
#[inline(never)]
fn recursive(x:u16, n:u32) -> u64 {
    if n == 0 { return x.into(); }
    recursive(x,n-1)
}
#[test]
#[should_panic(expected: ('blocked',))]
fn blocked() { guarded(1,false); }
#[test]
#[should_panic(expected: ('u64_add Overflow',))]
fn overflow() { ceiling(255,false); }
#[test]
fn control() {
    assert!(guarded(255,true)==255);
    assert!(ceiling(255,true)==256);
    assert!(recursive(123,5).try_into()==Option::<u16>::Some(123));
    assert!(unknown(65535,-1,true)==Some(65535));
    assert!(unknown(65535,-1,false)==None);
    assert!(unknown(65535,4294967295,false)==Some(4294967295));
    assert!(unknown(65535,4294967296,false)==None);
    assert!(full(340282366920938463463374607431768211455,0,true)==340282366920938463463374607431768211455);
    assert!(partial(255,false)==Some(255));
    assert!(partial(256,false)==None);
    assert!(partial(65535,true)==Some(255));
}
#[inline(never)]
fn batch(n:u32, a:u8, b:u16) -> u64 {
    let mut total:u64 = 0;
    let mut i:u32 = 0;
    while i < n {
        let x:u32 = (pick(a,b,i%2==0)+65535).try_into().unwrap();
        total += x.into();
        i += 1;
    };
    total
}
#[test]
fn loop_body() { assert!(batch(256,255,65535)==25198080); }
""")
    rng = random.Random(210)
    tests = {n: [] for n in NAMES if n!="unknown"}
    for i in range(64):
        def value(w):
            return [0,2**w-1,1,2**(w-1),rng.randrange(2**w)][min(i,4)]
        a,b,x,y,d = [value(w) for w in (8,16,32,32,128)]
        flag = ("true" if i%2 else "false")
        lower = a + b*256
        wide = x + y*(2**32)
        observed = 255 if i%2 else b
        expectations = {
            "direct": (str(b), b+65535),
            "choice": (f"{a},{b},{flag}", (a if i%2 else b)+65535),
            "chain": (f"{a},{b}", lower),
            "full": (f"{d},{b},{flag}", d if i%2 else b),
            "shared": (f"{x},{y}", (wide,wide)),
            "partial": (f"{b},{flag}", f"Some({observed})" if observed<=255 else "None")
        }
        for name,(args,result) in expectations.items():
            tests[name].append(f"assert!({name}({args})=={result});")
        tests["effects"].append(f"assert!(effects({a},{b},ref log)=={lower});")
        tests["effects"].append(f"assert!(log==array![{a},{b},{lower}]);")
        tests["effects"].append("let mut log = array![];")
    tests["effects"].pop()
    tests["effects"].insert(0, "let mut log = array![];")
    for name, statements in tests.items():
        parts.append(f"#[test]\nfn check_{name}() {{")
        parts.extend(statements)
        parts.append("}")
    return "\n".join(parts)+"\n"


bench.source = source
if __name__ == "__main__":
    bench.main()
