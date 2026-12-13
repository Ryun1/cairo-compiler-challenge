"""Independent expected values for cuts, unsigned subtraction and escaped outputs."""
from fixtures import M, bench


def source():
    chunks = ["""
#[inline(never)]
fn running(balance:u128, charge:u128, x:u8,y:u64,z:u32)->u128 {
    let p = charge + x.into() + y.into() + z.into();
    balance + p
}
#[inline(never)]
fn reverse(balance:u128, charge:u128, x:u8,y:u64,z:u32)->u128 {
    let p = Into::<u8,u128>::into(x) + charge;
    let q = Into::<u64,u128>::into(y) + p;
    let r = Into::<u32,u128>::into(z) + q;
    r + balance
}
#[inline(never)]
fn roots(a:u128,b:u128,x:u8,y:u64,z:u32)->(u128,u128) {
    (a+x.into()+y.into(), b+y.into()+z.into())
}
#[inline(never)]
fn split(a:u128,b:u128,x:u8,y:u64,z:u32)->u128 {
    (a+x.into()+y.into()) + (b+y.into()+z.into())
}
#[inline(never)]
fn open(a:u128,b:u128,x:u8,y:u64,z:u32)->u128 {
    let p = a + x.into();
    let q = p + y.into();
    let r = p + z.into();
    q + r + b
}
#[inline(never)]
fn repeated(a:u128,b:u128,x:u8,y:u64,z:u32)->u128 {
    let p = a + x.into() + y.into();
    let q = p + z.into();
    let r = p + b;
    q + r
}
#[inline(never)]
fn debit(a:u128,b:u128,x:u8,y:u64,z:u32)->u128 {
    a - x.into() - y.into() - z.into() - b
}
#[inline(never)]
fn reverse_debit(a:u128,b:u128,x:u8,y:u64,z:u32)->u128 {
    a - b - x.into() - y.into() - z.into()
}
#[inline(never)]
fn escaped(a:u128, x:u64,y:u32,z:u16)->(u128,u128) {
    let p = a + x.into();
    let q = p + y.into() + z.into();
    (p,q)
}
#[test]
fn escaping() {
    assert!(escaped(3,7,11,13)==(10,34));
}
"""]
    expressions = {
        "running": lambda a,b,x,y,z: a+b+x+y+z,
        "reverse": lambda a,b,x,y,z: a+b+x+y+z,
        "roots": lambda a,b,x,y,z: (a+x+y,b+y+z),
        "split": lambda a,b,x,y,z: a+b+x+y+y+z,
        "open": lambda a,b,x,y,z: 2*(a+x)+y+z+b,
        "repeated": lambda a,b,x,y,z: 2*(a+x+y)+z+b,
        "debit": lambda a,b,x,y,z: a-b-x-y-z,
        "reverse_debit": lambda a,b,x,y,z: a-b-x-y-z,
    }
    for name,expr in expressions.items():
        sub = "debit" in name
        chunks.append(f"#[test]\nfn ok_{name}() {{")
        for i in range(24):
            args = (2**120+i, 2**108-i, i*9, 2**64-1-i, 2**32-4*i-1)
            expected = expr(*args)
            chunks.append(f"    assert!({name}({','.join(map(str,args))}) == {expected});")
        chunks.append("}")
        # Distinct checks, including an overflowing second root on its own.
        if sub:
            failing = [(0,0,1,0,0),(1,0,1,1,0),(2,0,1,1,1),(3,1,1,1,1)]
        else:
            failing = [(M,0,1,0,0),(0,M,1,1,0),(0,M-1,1,1,1),(M,0,0,1,0)]
        for i,args in enumerate(failing):
            result = expr(*args)
            assert (max(result)>M if isinstance(result,tuple) else not 0<=result<=M)
            chunks.append(f"""#[test]
#[should_panic(expected: ('u128_{'sub' if sub else 'add'} Overflow',))]
fn fail_{i}_{name}() {{ {name}({','.join(map(str,args))}); }}""")
    return "\n".join(chunks)+"\n"


bench.source = source
if __name__=="__main__":
    bench.main()
