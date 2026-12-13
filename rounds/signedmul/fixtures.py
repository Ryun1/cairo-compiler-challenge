"""Cross-sign products, linear combinations, store/reuse, failures and vector workloads."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"induction"))
import bench


def dot(xs, width):
    limit = 1 << (width-1)
    result = 0
    for a, b in zip(xs[::2], xs[1::2], strict=True):
        result += a*b
        if not -limit <= result < limit:
            return None, f"i{width}_add " + ("Overflow" if result >= limit else "Underflow")
    return result, None


def source():
    chunks = []
    def test(name, call, expected, failure=None):
        chunks.append("#[test]")
        if failure:
            chunks.append(f"#[should_panic(expected: ('{failure}',))]")
            body = f"{call};"
        else:
            body = f"assert!({call} == {expected});"
        chunks.append(f"fn {name}() {{ {body} }}")

    for w in (8, 16, 32):
        lo = -(1 << (w-1))
        hi = -lo-1
        for k in (2*w, 4*w):
            for n in (1, 2, 5, 12):
                name = f"dot_{w}_{k}_{n}"
                args = ",".join(f"x{i}:i{w}" for i in range(2*n))
                decl = " ".join(f"let a{i}:i{k} = x{i}.into();" for i in range(2*n))
                expr = " + ".join(f"a{2*i} * a{2*i+1}" for i in range(n))
                chunks.extend(["#[inline(never)]", f"fn {name}({args})->i{k} {{ {decl} {expr} }}"])
                for idx, pair in enumerate([(lo, lo), (hi, hi), (lo, hi), (hi, lo), (0, lo),
                                            (lo, -1), (1, -1)]):
                    xs = list(pair)*n
                    test(f"dot{idx}_{name}", f"{name}({','.join(map(str,xs))})", *dot(xs, k))
                xs = ([lo,lo,lo,lo,lo,hi,lo,hi]*n)[:2*n]
                test(f"cancel_{name}", f"{name}({','.join(map(str,xs))})", *dot(xs, k))
            name = f"select_{w}_{k}"
            chunks.append(f"""#[inline(never)]
fn {name}(a:i{w}, b:i{w}, flag:bool)->(i{k},i{k}) {{
    let x:i{k} = if flag {{ a.into() }} else {{ b.into() }};
    let y:i{k} = b.into();
    let p = x*y;
    (p, p - 7*x)
}}""")
            for i, (a,b) in enumerate([(lo,hi), (lo,lo), (hi,lo), (hi,hi), (0,0)]):
                for flag in (False,True):
                    x = a if flag else b
                    test(f"branch_{name}_{i}_{int(flag)}", f"{name}({a},{b},{str(flag).lower()})",
                         (x*b, x*b-7*x))
    for k in (16, 32, 64, 128):
        name = f"general_{k}"
        chunks.append(f"""#[inline(never)]
fn {name}(x:i{k}, y:i{k})->i{k} {{ x*y }}""")
        lo = -(1 << (k-1))
        hi = -lo-1
        for i, (a,b) in enumerate([(lo,-1), (lo,1), (hi,hi), (lo,0), (hi,-1), (lo,lo), (-2,hi)]):
            test(f"full_{k}_{i}", f"{name}({a},{b})", a*b,
                 None if lo <= a*b <= hi else f"i{k}_mul Overflow")
    chunks.append("""#[inline(never)]
fn weighted(mut events: Span<(i16,i16,i16,i16)>)->i64 {
    let mut net = 0_i64;
    while let Some(row) = events.pop_front() {
        let (a,b,c,d) = *row;
        let x:i64 = a.into();
        let y:i64 = b.into();
        let z:i64 = c.into();
        let t:i64 = d.into();
        let adjusted = x*y - z*t + 3*z - 5*x;
        net += adjusted;
    };
    net
}""")
    for n in (0,1,2,8,32,96,256):
        records = [tuple((i*(61+j*173)+j*23731)%65536-32768 for j in range(4)) for i in range(n)]
        test(f"weighted_{n}", f"weighted(array!{records}.span())",
             sum(a*b-c*d+3*c-5*a for a,b,c,d in records))
    return "\n".join(chunks)+"\n"


bench.source = source
if __name__ == "__main__":
    bench.main()
