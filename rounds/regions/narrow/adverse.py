"""Probe the exact mixed-width crossover, loop cap, aliasing and full-width composition."""
from fixtures import bench,word,R,M


def source():
    chunks=["""
#[inline(never)]
fn prefix(a:u256,b:u256,c:u256,d:u256,e:u64)->u256 {
    a-b-c-d-e.into()
}
#[inline(never)]
fn suffix(a:u256,b:u256,c:u256,d:u256,e:u64)->u256 {
    a-e.into()-b-c-d
}
#[test]
fn full_then_narrow(){ assert!(prefix(20,1,2,3,4)==10); }
#[test]
fn narrow_then_full(){ assert!(suffix(20,1,2,3,4)==10); }
#[inline(never)]
fn branches(a:u256,b:u16,c:u32,d:u64,rev:bool)->u256 {
    if rev { a-d.into()-c.into()-b.into() }
    else { a-b.into()-c.into()-d.into() }
}
#[test]
fn multiple_blocks() {
    assert!(branches(100,10,20,30,true)==40);
    assert!(branches(100,10,20,30,false)==40);
}
#[inline(never)]
fn extra(a:u256,b:u16,c:u32,d:u64)->(u256,u256) {
    let p=a-b.into();
    let q:u256=c.into();
    let v=p-q-d.into();
    (q,v)
}
#[test]
fn escaped_widening(){ assert!(extra(100,10,20,30)==(20,40)); }
#[inline(never)]
fn alias(a:u256,b:u64)->u256 {
    let x:u256=b.into();
    a-x-x-x-x-x-x
}
#[test]
fn shared(){ assert!(alias(100,10)==40); }
#[inline(never)]
fn max_half(a:u256,b:u128,c:u128,d:u128,e:u128,f:u128,g:u128)->u256 {
    a-b.into()-c.into()-d.into()-e.into()-f.into()-g.into()
}
#[test]
fn cutoff_low() { assert!(max_half(100,10,20,30,4,5,6)==25); }
#[test]
fn cutoff_high() {
    let f=0xffffffffffffffffffffffffffffffff;
    assert!(max_half(u256 {low: 0,high: 6},f,f,f,f,f,f)==6);
}
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn cutoff_short() {
    let f=0xffffffffffffffffffffffffffffffff;
    max_half(u256 {low: 0,high: 5},f,f,f,f,f,f);
}
"""]
    for n,w in [(256,64),(257,128)]:
        chunks.append(f"#[inline(never)]\nfn cap{n}(a:u256,x:u{w})->u256{{")
        chunks.append("   let c:u256=x.into();")
        chunks.append("   let p0=a;")
        for i in range(n):
            chunks.append(f"   let p{i+1}=p{i}-c;")
        x=2**w-1
        chunks.append(f"""   p{n}
}}
#[test]
fn limit_{n}(){{ assert!(cap{n}({word(n*x)},{x})==0); }}
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn final_failure_{n}(){{ cap{n}({word(n*x-1)},{x}); }}
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn early_failure_{n}(){{ cap{n}(0,{x}); }}""")
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
