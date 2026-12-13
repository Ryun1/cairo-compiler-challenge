"""Check static operands, definitions with cheap high halves and modular aliases."""
from fixtures import bench, word, R, M


def source():
    parts=["""
#[inline(never)]
fn narrow(a:u64,b:u32,c:u16,d:u8)->u256{
    let w:u256=a.into();
    let x:u256=b.into();
    let y:u256=c.into();
    let z:u256=d.into();
    w+x+y+z
}
#[inline(never)]
fn half(a:u128,b:u128,c:u128,d:u128)->u256{
    let w=u256{low:a,high:0};
    let x=u256{low:b,high:0};
    let y=u256{low:c,high:0};
    let z=u256{low:d,high:0};
    w+x+y+z
}
#[inline(never)]
fn pure(a:u256,b:u256,c:u256,d:u256)->u256{
    a+b+c+d
}
#[inline(never)]
fn mixed(a:u256,b:u128,c:u128,d:u128)->u256{
    let x=u256{low:b,high:0};
    let y=u256{low:c,high:0};
    let z=u256{low:d,high:0};
    a+x+y+z
}
#[inline(never)]
fn constants()->u256{
    let a=1_u256;
    let b=2_u256;
    let c=3_u256;
    let d=4_u256;
    a+b+c+d
}
#[inline(never)]
fn one(a:u256)->u256{
    let b=2_u256;
    let c=3_u256;
    let d=4_u256;
    a+b+c+d
}
#[inline(never)]
fn twice(a:u256,b:u256)->u256{
    a+b+a+b
}
#[inline(never)]
fn repeated(a:u256)->u256{
    a+a+a+a
}
#[inline(never)]
fn escaped(a:u256,b:u256,c:u256,d:u256)->(u256,u256){
    let p=a+b;
    let q=p+c;
    let r=p+d;
    (q,r)
}
#[test]
fn known_narrow(){ assert!(narrow(42,8,4,2)==56); }
#[test]
fn known_half(){ assert!(half(42,8,4,2)==56); }
#[test]
fn call_narrow(){
    let a:u64=42;
    assert!(pure(a.into(),8,4,2)==56);
}
#[test]
fn known_mixed(){ assert!(mixed(42,8,4,2)==56); }
#[test]
fn all_constant(){ assert!(constants()==10); }
#[test]
fn one_dynamic(){ assert!(one(42)==51); }
#[test]
fn two_dynamic(){ assert!(twice(42,8)==100); }
#[test]
fn same_input(){ assert!(repeated(42)==168); }
#[test]
fn disconnected(){ assert!(escaped(42,8,4,2)==(54,52)); }
#[derive(Copy, Drop)]
struct Pair { low:u128, high:u128 }
impl U256Add of Add<Pair> {
    fn add(lhs:Pair,rhs:Pair)->Pair { Pair {low:lhs.high, high:rhs.low} }
}
#[inline(never)]
fn lookalike(a:Pair,b:Pair,c:Pair,d:Pair)->Pair{ a+b+c+d }
#[test]
fn custom(){
    let a=Pair { low:1,high:2 };
    let b=Pair { low:3,high:4 };
    let c=Pair { low:5,high:6 };
    let d=Pair { low:7,high:8 };
    let r=lookalike(a,b,c,d);
    assert!(r.low==5 && r.high==7);
}
"""]
    parts.append("#[inline(never)]\nfn alias(x0:u256,y:u256)->u256{")
    for i in range(192):
        parts.append(f"    let x{i+1}=x{i}+x{i};")
    parts.append(f"""    x192 + y
}}
#[test]
fn long_zero(){{ assert!(alias(0,1)==1); }}
#[test]
#[should_panic(expected: ('u256_add Overflow',))]
fn field_alias(){{ alias({word((2**59+17)*R)},{word(R)}); }}
#[test]
#[should_panic(expected: ('u256_add Overflow',))]
fn maximum(){{ one({word(M)}); }}""")
    return "\n".join(parts)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
