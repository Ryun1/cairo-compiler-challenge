"""Full u128 sums. Independent exact arithmetic checks every operand slot."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "induction"))
import bench

M = 2**128 - 1
GRAPHS = {}
for n in (*range(2, 11), 15, 31):
    edges = [(0, 1)] + [(n + i, i + 1) for i in range(1, n)]
    GRAPHS[f"flat_{n}"] = ([128] * (n + 1), edges)
    GRAPHS[f"mixed_{n}"] = ([128] + [[8, 16, 32, 64][i%4] for i in range(n)], edges)
GRAPHS["tree"] = ([128]*16, [(2*i, 2*i+1) for i in range(15)])
GRAPHS["shared"] = ([128]*8, [(0,1),(2,3),(4,5),(6,7),(8,9),(10,11),(12,13),(12,14),(15,14)])


def fixture(name):
    widths, edges = GRAPHS[name]
    args = ", ".join(f"x{i}: u{w}" for i,w in enumerate(widths))
    lines = [f"pub fn {name}({args}) -> u128 {{"]
    for i,w in enumerate(widths):
        if w != 128:
            lines.append(f"    let x{i}: u128 = x{i}.into();")
    for v, (a,b) in enumerate(edges, len(widths)):
        lines.append(f"    let x{v} = x{a} + x{b};")
    return "\n".join(lines + [f"    x{len(widths)+len(edges)-1}", "}"]) + "\n"


def oracle(xs, name):
    widths, edges = GRAPHS[name]
    assert len(xs)==len(widths) and all(0<=x<2**w for x,w in zip(xs,widths))
    values = list(xs)
    for i,(a,b) in enumerate(edges):
        value = values[a]+values[b]
        if value>M:
            return None, i
        values.append(value)
    return values[-1], None


def source():
    chunks = [(HERE/"controls.cairo").read_text()]
    for name,(widths,edges) in GRAPHS.items():
        n = len(widths)
        chunks.append("#[inline(never)]\n" + fixture(name))
        chunks.append(f"#[test]\nfn success_{name}() {{")
        for i in range(24):
            xs = [(i+1)*(j+1)**2 % 251 for j in range(n)]
            if i%4 == 0:
                weight, _ = oracle([1]+[0]*(n-1),name)
                xs = [M//weight]+[0]*(n-1)
            expected, _ = oracle(xs,name)
            assert expected is not None
            chunks.append(f"    assert!({name}({', '.join(map(str,xs))}) == {expected});")
        chunks.append("}")
        late = [M]+[0]*(n-2)+[1]
        if name=="shared":
            late = [M//3+1]+[0]*(n-1)
        for label, xs in (("early",[M,1]+[0]*(n-2)), ("late",late)):
            value, at = oracle(xs,name)
            assert value is None and at==(0 if label=="early" else len(edges)-1)
            chunks.append(f"""#[test]
#[should_panic(expected: ('u128_add Overflow',))]
fn {label}_{name}() {{ {name}({', '.join(map(str,xs))}); }}""")
    # Incorrectly accepting an arbitrary DAG as a single field expression
    # would map this positive overflow to zero (exactly the Cairo prime).
    chunks.append("#[inline(never)]\nfn alias(x0: u128, y: u128) -> u128 {")
    for i in range(192):
        chunks.append(f"    let x{i+1} = x{i} + x{i};")
    chunks.append(f"""    x192 + y
}}
#[test]
fn long_zero() {{ assert!(alias(0, 1) == 1); }}
#[test]
#[should_panic(expected: ('u128_add Overflow',))]
fn field_alias() {{ alias({2**59+17}, 1); }}""")
    return "\n".join(chunks) + "\n"


bench.source = source
if __name__ == "__main__":
    bench.main()
