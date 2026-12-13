"""Signed joins, both reachable failures and mixed-width nested joins."""
from pathlib import Path
import sys
from itertools import combinations

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    chunks=[]
    def test(name,body,panic=None):
        chunks.append("#[test]")
        if panic:
            chunks.append(f"#[should_panic(expected: ('{panic}',))]")
        chunks.append(f"fn {name}(){{ {body}; }}")
    for w,k in combinations([8,16,32,64,128],2):
        name=f"choose_{w}_{k}"
        chunks.extend(["#[inline(never)]",f"""fn {name}(a:i{w},b:i{w},flag:u8)->(i{k},i{k},i{k}) {{
            let x:i{k}=a.into();
            let y:i{k}=b.into();
            let left=if flag<2 {{x-y}} else {{x+y}};
            let right=match flag {{
                0=>left,
                1=>-11,
                2=>y-x,
                _=>x,
            }};
            let net=if flag==1 {{left+right}} else {{left-right}};
            (left,right,net+y)
        }}"""])
        top=2**(w-1)
        for j,(a,b) in enumerate([(-top,top-1),(top-1,-top),(-top,-top),(0,0)]):
            for flag in range(4):
                left=a-b if flag<2 else a+b
                right=[left,-11,b-a,a][flag]
                net=left+(right if flag==1 else -right)+b
                for value in (left,right,net):
                    assert -(1<<(k-1))<=value<(1<<(k-1))
                test(f"check_{name}_{j}_{flag}",f"assert!({name}({a},{b},{flag})==({left},{right},{net}))")
    chunks.append("""#[inline(never)]
fn ledger(input:Span<(i16,i32,bool)>)->i64 {
    let mut total=0_i64;
    for item in input {
        let (value, prior, reverse)=*item;
        let x:i64=value.into(); let y:i64=prior.into();
        let movement=if reverse {y-x} else {x-y};
        let fee:i64=if reverse {-3} else {7};
        let adjusted=movement+fee;
        total+=adjusted;
    };
    total
}
#[inline(never)]
fn unsafe_leg(a:i16,b:i32,wide:bool)->i32 {
    let x:i32=a.into();
    let y=if wide {b} else {x};
    (y+x)-x
}
#[inline(never)]
fn observe(a:i16,b:i16,choose:bool)->(i32,i32) {
    let x:i32=a.into();
    let y:i32=b.into();
    let v=if choose {x-y} else {x};
    (v, v+y)
}
#[inline(never)]
fn before(a:i16,b:i16,take:bool)->i64 {
    let x:i64=a.into();
    let y=if take {let z:i64=b.into(); z} else {panic_with_felt252('earlier')};
    x-y
}""")
    test("under","unsafe_leg(-1,-2147483648,true)","i32_add Underflow")
    test("over","unsafe_leg(1,2147483647,true)","i32_add Overflow")
    test("narrow","assert!(unsafe_leg(1,2147483647,false)==1)")
    test("early","before(0,0,false)","earlier")
    test("keep","assert!(before(-50,7,true)==-57)")
    test("exposed","assert!(observe(-5,8,true)==(-13,-5))")
    test("other","assert!(observe(-5,8,false)==(-5,3))")
    for n in (0,1,2,16,32,96):
        for mode in range(3):
            xs=[(i*67-3030,i*793721-9174238,bool(i%2 if mode==2 else mode)) for i in range(n)]
            expected=sum((b-a-3 if rev else a-b+7) for a,b,rev in xs)
            values=str(xs).lower()
            test(f"batch_{n}_{mode}",f"assert!(ledger(array!{values}.span())=={expected})")
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
