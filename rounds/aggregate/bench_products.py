"""Typed data crossing a retained call, including mutation, aliases, and failures."""
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"induction"))
import bench
from measure import ENV, WORK, digest, host, revision

PACKETS = ("nested", "fixed", "felt", "flat")
NAMES = PACKETS + ("recur", "changing")


def source():
    parts = ["#[inline(never)]\n" + (HERE/(name+".cairo")).read_text() for name in NAMES]
    parts.append("""
#[inline(never)]
fn recorded(n: u32, a: u8, b: u16) -> Array<u32> {
    let mut log = array![];
    record(n, (a.into(), b.into()), ref log);
    log
}
fn record(n: u32, p: (u64,u64), ref log: Array<u32>) {
    if n != 0 {
        let (a,b) = p;
        let width: u32 = (a + b).try_into().unwrap();
        log.append(width + n);
        record(n - 1, p, ref log);
        log.append(n);
    }
}
#[inline(never)]
fn asymmetric(x: felt252, a:u8, b:u16, c:u8) -> (u32,u32,u32,u32,u32,u32) {
    sums_felt((x,a.into(),b.into(),c.into()))
}
#[inline(never)]
fn shared(x:u8,y:u16) -> ((u32,u32,u32,u32,u32,u32),u64,u64) {
    let p:(u64,u64)=(x.into(),y.into());
    let (a,b)=p;
    (sums_nested(Packet {lo:p,hi:p}),b,a)
}
#[test]
fn effects() {
    assert!(recorded(5, 255, 65535) == array![65795,65794,65793,65792,65791,1,2,3,4,5]);
}
#[test]
fn alias() {
    assert!(shared(5, 1000) == ((1005,10,1005,1005,2000,1005),1000,5));
}
#[test]
fn preserved_field() {
    assert!(asymmetric(-1,2,1000,255)==(1,999,254,1002,257,1255));
}
#[test]
#[should_panic(expected: ('u64_add Overflow',))]
fn accumulator_overflow() { recur(3,1,1,0xfffffffffffffffb); }
#[test]
#[should_panic(expected: ('u64_add Overflow',))]
fn unrestricted() { fold(1,(0xffffffffffffffff,1),0); }
#[test]
fn preserves_wide() { assert!(fold(2,(0xfffe0000,256),7)==8589672967); }
#[test]
fn varying() { assert!(changing(129,255,65535,0)==8495166); }
""")
    for n in [0, 1, 2, 64, 256]:
        parts.append(f"#[test]\nfn recur_{n}() {{ assert!(recur({n},255,65535,123)=={n*65790+123}); }}")
    rng = random.Random(61)
    rows = [[0]*4, [255,65535,255,65535], [0,1,2,3], [17,135,91,3]]
    for _ in range(60):
        rows.append([rng.randrange(1<<w) for w in (8,16,8,16)])
    for name in PACKETS:
        parts.append(f"#[test]\nfn check_{name}() {{")
        for args in rows:
            expect = tuple(x+y for i,x in enumerate(args) for y in args[i+1:])
            parts.append(f"    assert!({name}{tuple(args)} == {expect});")
        parts.append("}")
    return "\n".join(parts)+"\n"


bench.source = source
if __name__ == "__main__":
    bench.main()
