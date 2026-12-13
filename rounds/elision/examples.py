"""Independent Euclidean outputs, arithmetic controls and panic payloads."""
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "induction"))
import bench

WORD = 2**128
DIVISORS = (1, 2, 10_000, 10**18, 2**122-1, 2**122, WORD-1, WORD, WORD+17, WORD**2-1)


def source():
    rng = random.Random(0xF17)
    code = [(HERE/"workloads.cairo").read_text()]
    for k, d in enumerate(DIVISORS):
        code.append(f"""
#[inline(never)]
fn split_{k}(input:u128) -> (u256,u256) {{
    let x:u256 = input.into();
    (x / {d}, x % {d})
}}
#[test]
fn boundary_{k}() {{""")
        for value in sorted({0,1,WORD//2,WORD-1,d-1,d,d+1,rng.randrange(WORD)}):
            if value < WORD:
                code.append(f"    assert!(split_{k}({value}) == {divmod(value,d)});")
        code.append("}")
    for n in (0,1,16,96):
        values = [rng.randrange(WORD) for _ in range(n)]
        expected = sum(v // 10_000 for v in values)
        code.append(f"""#[test]
fn pricing_{n}() {{
    assert!(accumulate(array!{values}.span()) == {expected});
}}""")
    for tag, f, bits in (("word", "scale", 128), ("short", "price", 64)):
        code.append(f"#[test]\nfn products_{tag}() {{")
        for a,b in ((0,1), (1,18), (13,7), (2**bits-1,2**bits-1),
                    (rng.randrange(2**bits),rng.randrange(2**bits))):
            code.append(f"    assert!({f}({a}, {b}) == {a*b//100});")
        code.append("}")
    code.append("#[test]\nfn wide_control() {")
    for v in (0, 1, WORD-1, WORD, WORD+1, WORD**2-1, rng.randrange(WORD**2)):
        code.append(f"    assert!(unbounded({v}) == {divmod(v,10000)});")
    code.append("}")
    code.append("#[test]\nfn runtime_inputs() {")
    for x,d in ((0,1), (1,1), (17,2), (WORD-1,WORD-1), (WORD-1,WORD//2+1),
                (WORD//2, WORD-1), (rng.randrange(WORD),rng.randrange(1, WORD))):
        code.append(f"    assert!(rate({x},{d}) == {divmod(x,d)});")
    code.append("}")
    return "\n".join(code)+"\n"


bench.source = source
if __name__=="__main__":
    bench.main()
