"""Exercise both routes, multiple stages, independent roots and a large suffix."""
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"induction"))
import bench


def source():
    rng = random.Random(51009)
    w = 1 << 128
    xs = [0,1,2,15,16,17,30,31,32,33,254,255,256,257,65535,65536,
          (1<<64)-1,1<<64,(1<<64)+1,w-2,w-1]
    xs += [rng.randrange(w) for _ in range(64-len(xs))]
    cases = [
        ("quotient", "x / 16 / 4", lambda x: x//16//4),
        ("remainder", "x % 256 / 4", lambda x: x%256//4),
        ("mixed", "x / 17 % 65536 / 256", lambda x: x//17%65536//256),
        ("unsafe_product", "x / 18446744073709551616 % 18446744073709551616",
         lambda x: x//(1<<64)%(1<<64)),
        ("independent", "x % 65536 + x / 65536", lambda x:x%65536+x//65536),
    ]
    code = []
    for name, expression, evaluate in cases:
        code += ["#[inline(never)]", f"fn {name}(x:u128) -> u128 {{ {expression} }}",
                 "#[test]", f"fn test_{name}() {{"]
        code.extend(f"    assert!({name}({x}) == {evaluate(x)});" for x in xs)
        code.append("}")
    return "\n".join(code)+"\n"


bench.source = source
if __name__ == "__main__":
    bench.main()
