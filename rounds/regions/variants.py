"""Permuted widened trees, disjoint roots and a shared-width stress case."""
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "induction"))
import bench


def source():
    rng = random.Random(131227)
    parts = []
    for w in (16,32,64):
        mask = 2**w-1
        for i in range(6):
            fn = f"permuted_{w}_{i}"
            # Both trees have widened leaves and unrelated roots.
            widths = [w, 8, w, rng.choice([v for v in (8,16,32) if v<w])]*2
            args = ", ".join(f"x{j}: u{k}" for j,k in enumerate(widths))
            expressions = [f"x{j}" if k==w else f"Into::<u{k},u{w}>::into(x{j})"
                           for j,k in enumerate(widths)]
            roots = []
            for offset in (0,4):
                pool = expressions[offset:offset+4]
                rng.shuffle(pool)
                if i%2==0:
                    a,b,c,d = pool
                    roots.append(f"({a}+{b})+({c}+{d})")
                else:
                    while len(pool)>1:
                        a,b = pool.pop(),pool.pop()
                        pool.append(f"({a}+{b})")
                    roots.append(pool[0])
            parts += ["#[inline(never)]", f"fn {fn}({args}) -> (u{w},u{w}) {{",
                      f"    ({roots[0]}, {roots[1]})", "}",
                      "#[test]", f"fn ok_{fn}() {{"]
            for idx in range(12):
                xs = [rng.randrange(1 << min(k,w-2)) for k in widths]
                if idx%2==0:
                    xs[0]=mask-sum(xs[1:4])
                if idx%3==0:
                    xs[4]=mask-sum(xs[5:])
                assert all(0<=v<2**k for v,k in zip(xs,widths))
                assert max(sum(xs[:4]),sum(xs[4:]))<=mask
                parts.append(f"    assert!({fn}({', '.join(map(str,xs))}) == ({sum(xs[:4])},{sum(xs[4:])}));")
            parts.append("}")
            for side in (0,1):
                xs = [0]*8
                xs[4*side:4*side+2]=[mask,1]
                assert [sum(xs[:4])>mask,sum(xs[4:])>mask]==[side==0,side==1]
                parts += ["#[test]", f"#[should_panic(expected: ('u{w}_add Overflow',))]",
                          f"fn fail_{fn}_{side}() {{ {fn}({', '.join(map(str,xs))}); }}"]
    parts += ["#[inline(never)]", "fn stress(x0: u64) -> u64 {"]
    for i in range(70):
        parts.append(f"    let x{i+1} = x{i} + x{i};")
    parts += ["    x70", "}", "#[test]", "fn all_zero() { assert!(stress(0)==0); }",
              "#[test]", "#[should_panic(expected: ('u64_add Overflow',))]",
              "fn too_large() { stress(1); }"]
    return "\n".join(parts)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
