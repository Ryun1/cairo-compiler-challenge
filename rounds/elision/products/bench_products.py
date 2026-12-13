"""Compare mixed product specializations with the entire prior division suite."""
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "runtime"))
import bench_runtime

WORD = 2**64


def source():
    rng = random.Random(0xF1175)
    code = [bench_runtime.source(), (HERE / "orders.cairo").read_text()]
    for n in (0,1,16,96):
        orders = [(rng.randrange(WORD), rng.randrange(WORD)) for _ in range(n)]
        expected = sum((x*y)//10000 for x,y in orders)
        code.append(f"""#[test]
fn invoice_{n}() {{
    assert!(invoice(array!{orders}.span()) == {expected});
}}""")
    for name, expected, bits in (
        ("raw_product", lambda x,y: x*y, 64),
        ("separate_limbs", lambda x,y: (x*y,0), 64),
        ("high_denominator", lambda x,y: x*y, 64),
        ("high_product", lambda x,y: (x*y)//100, 128),
        ("high_price", lambda x,y: ((WORD**2+x)*y)//100, 64),
    ):
        code.append(f"#[test]\nfn {name}_cases() {{")
        for x,y in [(0,1), (1,1), (9,11), (10,10), (101,100), (WORD-1,2**bits-1),
                    (WORD//2, 2**(bits-1)), (WORD-1,0), (rng.randrange(WORD), rng.randrange(2**bits))]:
            code.append(f"    assert!({name}({x},{y}) == {expected(x,y)});")
        code.append("}")
    code.append("#[test]\nfn pro_rata_cases() {")
    for x,y in ((0,1),(1,1),(1,0),(13,31),(WORD-1,2**32-1)):
        for d in (1, 2, 10000, 10**18, WORD**2-1):
            code.append(f"    assert!(pro_rata({x},{y},{d}) == {x*y//d});")
    code.append("}")
    return "\n".join(code)+"\n"


bench = bench_runtime.examples.bench
bench.source = source
if __name__ == "__main__":
    bench.main()
