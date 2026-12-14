"""Division limits and invocation order at the specialization boundary."""
from apps import HERE
from fixtures import R,K,M,bench
import random

P=2**251+17*2**192+1
DEGREE=(1,2,K-1,K,K+1,R-1,R,R+1,P-1,P,P+1,M-1,M)


def vectors():
    rng=random.Random(249)
    for i,d in enumerate(DEGREE):
        for name,items in (
            ("tiny",[(0,0),(1,1),(11,7),(K-1,K)]),
            ("small",[(R-1,R-1),(R-1,K+1),(K+1,R-2),(M%R,d%R)]),
            ("left",[(R,0),(R,R-1),(R+1,7),(M,R-1)]),
            ("right",[(0,R),(R-1,R),(7,R+1),(R-1,M)]),
            ("large",[(R,R),(P,P),(M-1,M-1),(M,M)]),
            ("random",[(rng.getrandbits(256),rng.getrandbits(256)) for _ in range(4)]),
        ):
            yield f"{name}_{i}",d,items


def source():
    code=[(HERE/"controls.cairo").read_text()]
    for name,d,items in vectors():
        code.append(f"#[test]\nfn {name}() {{")
        for x,y in items:
            q,r=divmod(x*y,d)
            words=[q//R**i%R for i in range(4)]
            code.append(f"    let (q, r) = full({x}, {y}, {d});")
            code.extend(f"    assert!(q.limb{i} == {v});" for i,v in enumerate(words))
            code.append(f"    assert!(r == {r});")
        code.append("}")
    return "\n".join(code)+"\n"


if __name__=="__main__":
    bench.source=source
    bench.main()
