"""Differential fixtures for the u128 product witness, using Python integer arithmetic."""
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"induction"))
import bench
from measure import ENV, WORK, digest, revision

NAMES = ("widen","wide","words","restore","partial","carry","checked")
R = 1 << 64
P = R*R


def source():
    code = ["#[inline(never)]\n" + (HERE/(n+".cairo")).read_text() for n in NAMES]
    code.append("""
#[inline(never)]
fn top(x:u64) -> u128 {
    let a:u128 = x.into();
    a * 0x10000000000000001
}
#[inline(never)]
fn extra(x:u64,y:u64,z:u64) -> u128 {
    let a:u128 = x.into();
    let b:u128 = y.into();
    a * b + z.into()
}
#[inline(never)]
fn mixed(x:u64,y:u64,z:u128) -> u128 {
    let a:u128 = x.into();
    let b:u128 = y.into();
    a * b + z
}
#[inline(never)]
fn both(a:u128,b:u128) -> u256 {
    core::num::traits::WideMul::wide_mul(a,b)
}
#[inline(never)]
fn log(x:u64,y:u64,ref values:Array<u128>) {
    let a:u128=x.into();
    let b:u128=y.into();
    values.append(a);
    let v = a*b;
    values.append(v);
    values.append(b);
}
#[test]
#[should_panic(expected: ('u128_mul Overflow',))]
fn rollover() { carry(0xffffffffffffffff); }
#[test]
#[should_panic(expected: ('u128_mul Overflow',))]
fn overflow() { checked(0xffffffffffffffffffffffffffffffff,2); }
#[test]
#[should_panic(expected: ('u128_add Overflow',))]
fn later_failure() { mixed(1,1,0xffffffffffffffffffffffffffffffff); }
""")
    rng = random.Random(14217)
    vectors = [(x,y) for x in (0,1,2,2**32,R-2,R-1) for y in (0,1,2,2**32,R-2,R-1)]
    vectors += [(rng.randrange(R),rng.randrange(R)) for _ in range(28)]
    tests = {}
    for x,y in vectors:
        p, z = x*y, rng.randrange(R)
        value = x*R+y
        rev = y*R+x
        limbs = [value >> s & (2**32-1) for s in (96,64,32,0)]
        for name, expr in {
            "widen": f"widen({x},{y}) == {p}",
            "wide": f"wide({x},{y}) == {p}",
            "words": f"words{tuple(limbs)} == {value}",
            "restore": f"restore({value}) == {value}",
            "partial": f"partial({x},{y}) == " + (f"Some({p})" if p < R else "None"),
            "top": f"top({x}) == {x*(R+1)}",
            "extra": f"extra({x},{y},{z}) == {p+z}",
            "mixed": f"mixed({x},{y},{z}) == {p+z}",
            "both": f"both({value},{rev}) == {value*rev}",
            "carry": f"carry({x%(R-1)}) == {x%(R-1)*(R+2)}",
        }.items():
            tests.setdefault(name, []).append(f"assert!({expr});")
        tests.setdefault("log", []).append(
            f"let mut values = array![]; log({x},{y},ref values); assert!(values == array![{x},{p},{y}]);")
    for name, statements in tests.items():
        code += [f"#[test]\nfn test_{name}() {{", *statements, "}"]
    return "\n".join(code)+"\n"


bench.source = source
if __name__ == "__main__":
    bench.main()
