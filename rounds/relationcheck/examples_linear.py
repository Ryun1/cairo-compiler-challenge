"""Return all source intermediates so that liveness cannot hide a lost effect."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "signedparamscheck"))
from edges import sources as previous

PATTERNS = {
    "refund": ((0, "-", 1), (3, "+", 1)),
    "returning": ((0, "+", 1), (3, "-", 0)),
    "reverse": ((2, "-", 1), (2, "-", 3)),
    "grouped": ((1, "+", 2), (0, "-", 3), (4, "+", 1), (5, "+", 2)),
    "commuted": ((0, "+", 1), (3, "+", 2), (2, "+", 1), (5, "+", 0)),
    "overlap": ((0, "-", 1), (2, "-", 1), (3, "-", 4), (5, "+", 2)),
    "duplicates": ((0, "+", 1), (3, "+", 1), (4, "-", 1), (5, "-", 1)),
    "distinct": ((0, "-", 1), (3, "+", 2)),
    "negative": ((0, "-", 1), (3, "-", 0)),
    "restored": ((0, "-", 1), (3, "-", 2), (4, "+", 2), (5, "+", 1)),
}


def sources():
    out = {}
    for width in (8, 16, 32, 64, 128):
        t = f"i{width}"
        for label, pattern in PATTERNS.items():
            decl = "\n    ".join(
                f"let v{i} = v{x} {op} v{y};" for i, (x, op, y) in enumerate(pattern, 3)
            )
            ty = ", ".join([t] * len(pattern))
            result = ", ".join(f"v{i + 3}" for i in range(len(pattern)))
            out[
                f"{label}_{width}"
            ] = f"""pub fn apply(v0:{t}, v1:{t}, v2:{t}) -> ({ty}) {{
    {decl}
    ({result})
}}
"""
        out[
            f"observed_{width}"
        ] = f"""pub fn observe(a:{t}, b:{t}, c:{t}, flag:bool) -> ({t},{t},{t}) {{
    let mut log=array![];
    let x=a-b;
    log.append(x);
    let y=if flag {{ x }} else {{ c }};
    let z=y+b;
    (z,x+b,*log.at(0))
}}
"""
    out.update(
        {name: body for name, body in previous().items() if name.startswith("half_")}
    )
    return out
