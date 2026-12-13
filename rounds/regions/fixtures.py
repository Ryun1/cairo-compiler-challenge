"""Independent totals for DAGs, unknown inputs, failure boundaries and escapes."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "induction"))
import bench

WIDTHS = (8, 16, 32, 64)
GRAPHS = {
    # (lhs, rhs) selects either a named input or the result of an earlier row.
    "tree": (4, ((0,1), (2,3), (4,5))),
    "balanced": (8, ((0,1), (2,3), (8,9), (4,5), (6,7), (11,12), (10,13))),
    "shared": (4, ((0,1), (4,2), (4,3), (5,6))),
    "twice": (2, ((0,1), (2,2))),
    "network": (5, ((0,1), (2,3), (5,6), (6,4), (5,8), (9,7))),
}


def fixture(graph, width):
    n, nodes = GRAPHS[graph]
    ty = f"u{width}"
    args = ", ".join(f"x{i}: {ty}" for i in range(n))
    lines = [f"pub fn {graph}_{width}({args}) -> {ty} {{"]
    for v, (a,b) in enumerate(nodes, n):
        lines.append(f"    let x{v} = x{a} + x{b};")
    return "\n".join(lines+[f"    x{n+len(nodes)-1}", "}"])+"\n"


def oracle(xs, graph, limit):
    n, nodes = GRAPHS[graph]
    assert len(xs)==n and max(xs)<=limit
    values = list(xs)
    for i,(a,b) in enumerate(nodes):
        value = values[a]+values[b]
        if value>limit:
            return None, i
        values.append(value)
    return values[-1], None


def source():
    chunks = [(HERE/"boundaries.cairo").read_text()]
    for w in WIDTHS:
        m = (1 << w)-1
        for graph,(n,nodes) in GRAPHS.items():
            fn = f"{graph}_{w}"
            chunks.append("#[inline(never)]\n"+fixture(graph,w))
            chunks.append(f"#[test]\nfn success_{fn}() {{")
            for i in range(24):
                xs = [(i*(j+1)+j*j)%13 for j in range(n)]
                if i%4 == 0:
                    # An upper edge, allowing for sharing at the root.
                    weight, _ = oracle([1]+[0]*(n-1),graph,m)
                    xs = [m//weight]+[0]*(n-1)
                expected, _ = oracle(xs,graph,m)
                assert expected is not None
                chunks.append(f"    assert!({fn}({', '.join(map(str,xs))}) == {expected});")
            chunks.append("}")
            # Every graph starts with x0+x1. A root overflow can also
            # occur with no prior failure, e.g. a repeated partial sum.
            late = [(m+1)//2]+[0]*(n-1)
            if graph in ("tree", "balanced"):
                late[n//2] = (m+1)//2
            for label, xs in (("early",[m,1]+[0]*(n-2)), ("late",late)):
                value, at = oracle(xs, graph, m)
                assert value is None and at==(0 if label=="early" else len(nodes)-1)
                chunks.append(f"""#[test]
#[should_panic(expected: ('u{w}_add Overflow',))]
fn {label}_{fn}() {{ {fn}({', '.join(map(str,xs))}); }}""")
    return "\n".join(chunks)+"\n"


bench.source = source
if __name__ == "__main__":
    bench.main()
