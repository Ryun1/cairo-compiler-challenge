"""Hold back narrow, literal, repeated, and escaping definitions; test the 256 cap."""
from fixtures import bench, R, M, word


def source():
    chunks=["""
#[inline(never)]
fn narrow(a:u64,b:u32,c:u16,d:u8)->u256{
    let w:u256=a.into();
    let x:u256=b.into();
    let y:u256=c.into();
    let z:u256=d.into();
    w-x-y-z
}
#[inline(never)]
fn half(a:u128,b:u128,c:u128,d:u128)->u256{
    let w=u256{low:a,high:0};
    let x=u256{low:b,high:0};
    let y=u256{low:c,high:0};
    let z=u256{low:d,high:0};
    w-x-y-z
}
#[inline(never)]
fn mixed(a:u256,b:u128,c:u128,d:u128)->u256{
    let x=u256{low:b,high:0};
    let y=u256{low:c,high:0};
    let z=u256{low:d,high:0};
    a-x-y-z
}
#[inline(never)]
fn constants()->u256{
    let a=12_u256;
    let b=2_u256;
    let c=3_u256;
    let d=4_u256;
    a-b-c-d
}
#[inline(never)]
fn one(a:u256)->u256{
    let b=2_u256;
    let c=3_u256;
    let d=4_u256;
    a-b-c-d
}
#[inline(never)]
fn twice(a:u256,b:u256)->u256{ a-b-b-b }
#[inline(never)]
fn repeated(a:u256)->u256{ a-a-a-a }
#[inline(never)]
fn escaped(a:u256,b:u256,c:u256,d:u256)->(u256,u256){
    let p=a-b;
    let q=p-c;
    let r=p-d;
    (q,r)
}
#[test]
fn known_narrow(){ assert!(narrow(42,8,4,2)==28); }
#[test]
fn known_half(){ assert!(half(42,8,4,2)==28); }
#[test]
fn known_mixed(){ assert!(mixed(42,8,4,2)==28); }
#[test]
fn all_constant(){ assert!(constants()==3); }
#[test]
fn one_dynamic(){ assert!(one(42)==33); }
#[test]
fn two_dynamic(){ assert!(twice(42,8)==18); }
#[test]
fn same_input(){ assert!(repeated(0)==0); }
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn repeated_error(){ repeated(1); }
#[test]
fn disconnected(){ assert!(escaped(42,8,4,2)==(30,32)); }
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn negative_literal(){ one(8); }
"""]
    for count in (256,257):
        chunks.append(f"#[inline(never)]\nfn debit_{count}(x0:u256,y:u256)->u256{{")
        for i in range(count):
            chunks.append(f"    let x{i+1}=x{i}-y;")
        chunks.append(f"""    x{count}
}}
#[test]
fn cap_{count}(){{ assert!(debit_{count}({word(count*R)},{word(R-1)})=={count}); }}
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn late_{count}(){{ debit_{count}({word(count*(R-1)-1)},{word(R-1)}); }}
#[test]
#[should_panic(expected: ('u256_sub Overflow',))]
fn early_{count}(){{ debit_{count}(0,{word(M)}); }}""")
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
