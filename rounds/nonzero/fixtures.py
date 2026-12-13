"""Checked runtime division, invalid divisor paths and observable effects."""
from pathlib import Path
import random
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    rng=random.Random(529)
    code=[]
    for width in (8,16,32,64,128,256):
        t=f"u{width}"
        m=2**width-1
        rows=[(0,1),(1,m),(m,m),(m,1),(m,2),(m,2**(width//2)),(m,2**(width//2)-1)]
        rows += [(rng.randint(0,m),rng.randint(1,m)) for _ in range(9)]
        code.append(f"""
#[inline(never)]
fn part_{t}(x:{t},d:{t}) -> ({t},{t}) {{ (x/d, x%d) }}
#[inline(never)]
fn order_{t}(x:{t},d:{t}) -> ({t},{t}) {{ (x%d, x/d) }}
#[test]
#[should_panic(expected: ('Division by 0',))]
fn fail_{t}() {{ part_{t}(5,0); }}
#[test]
#[should_panic(expected: ('Division by 0',))]
fn fail_rev_{t}() {{ order_{t}(5,0); }}
#[test]
fn pairs_{t}() {{""")
        for x,d in rows:
            code.append(f"    assert!(part_{t}({x},{d})=={divmod(x,d)});")
            code.append(f"    assert!(order_{t}({x},{d})=={divmod(x,d)[::-1]});")
        code.append("}")
    code.append("""
#[inline(never)]
fn side_effects(x:u128, d:u128) -> Array<u128> {
    let mut out = array![x/d];
    out.append(123);
    out.append(x%d);
    out
}
#[test]
fn ordered() { assert!(side_effects(111,10)==array![11,123,1]); }

#[inline(never)]
fn conditional(x:u32,d:u32,flag:bool) -> (u32,u32) {
    let a = if flag { x/d } else { 91 };
    (a, x%d)
}
#[test]
fn nondominating() {
    assert!(conditional(37,11,true)==(3,4));
    assert!(conditional(37,11,false)==(91,4));
}
#[test]
#[should_panic(expected: ('Division by 0',))]
fn failure_partial() { conditional(7,0,false); }

#[inline(never)]
fn different(x:u64,d:u64,e:u64) -> (u64,u64) { (x/d,x%e) }
#[test]
fn operands() { assert!(different(105,10,11)==(10,6)); }
#[test]
#[should_panic(expected: ('Division by 0',))]
fn second_zero() { different(105,10,0); }

#[inline(never)]
fn split_invoices(raw:Span<u128>, parts:u128) -> (u128,u128) {
    let mut shares = 0_u128;
    let mut leftover = 0_u128;
    for price in raw {
        shares += *price / parts;
        leftover += *price % parts;
    };
    (shares,leftover)
}
""")
    for n in (0,1,32,96):
        data=[rng.randrange(10**9) for _ in range(n)]
        result=(sum(x//17 for x in data),sum(x%17 for x in data))
        code.append(f"""#[test]
fn invoices_{n}() {{ assert!(split_invoices(array!{data}.span(),17) == {result}); }}""")
    code.append("""
#[test]
fn zero_not_reached() { assert!(split_invoices(array![].span(),0)==(0,0)); }
#[test]
#[should_panic(expected: ('Division by 0',))]
fn zero_reached() { split_invoices(array![123].span(),0); }
""")
    return "\n".join(code)+"\n"


bench.source = source
if __name__=="__main__":
    bench.main()
