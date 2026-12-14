"""Whole-loop arithmetic and controls with independent exact return oracles."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    out=[(HERE/"sample.cairo").read_text(),"""
#[inline(never)]
fn net(items:Span<(i16,i16,u16)>)->(i64,u64) {
    let mut i=0;
    let mut cash=0_i64;
    let mut volume=0_u64;
    while i<items.len(){
        let (a,b,c)=*items.at(i);
        cash+=a.into();
        volume+=c.into();
        cash-=b.into();
        volume+=c.into();
        i+=1;
    };
    (cash,volume)
}

#[inline(never)]
fn snapshots(items:Span<(i16,i16)>)->(i64,Array<i64>){
    let mut i=0;
    let mut total=0_i64;
    let mut record=array![];
    while i<items.len(){
        let (a,b)=*items.at(i);
        total+=a.into();
        record.append(total);
        total-=b.into();
        i+=1;
    };
    (total,record)
}

#[inline(never)]
fn audited(items:Span<(i16,i16)>)->(i64,Array<i16>){
    let mut i=0;
    let mut total=0_i64;
    let mut record=array![];
    while i<items.len(){
        let (a,b)=*items.at(i);
        total+=a.into();
        record.append(b);
        total-=b.into();
        i+=1;
    };
    (total,record)
}

#[inline(never)]
fn opening(items:Span<(i16,i16)>, opening:i64)->i64{
    let mut i=0;
    let mut total=opening;
    while i<items.len(){
        let (a,b)=*items.at(i);
        total+=a.into();
        total-=b.into();
        i+=1;
    };
    total
}

#[inline(never)]
fn choose(items:Span<(i16,i16)>)->i64{
    let mut i=0;
    let mut total=0_i64;
    while i<items.len(){
        let (a,b)=*items.at(i);
        total+=a.into();
        if a<b {total-=b.into();}
        i+=1;
    };
    total
}

#[inline(never)]
fn excessive(items:Span<(i32,i32)>)->i64{
    let mut i=0;
    let mut total=0_i64;
    while i<items.len(){
        let (a,b)=*items.at(i);
        total+=a.into();
        total-=b.into();
        i+=1;
    };
    total
}

#[inline(never)]
fn too_wide(items:Span<(u32,u32)>)->u64{
    let mut i=0;
    let mut total=0_u64;
    while i<items.len(){
        let (a,b)=*items.at(i);
        total+=a.into();
        total+=b.into();
        i+=1;
    };
    total
}

#[test]
#[should_panic(expected: ('i64_add Overflow',))]
fn credit_first(){opening(array![(1,1)].span(),9223372036854775807);}
#[test]
#[should_panic(expected: ('i64_sub Underflow',))]
fn fee_first(){opening(array![(0,1),(1,0)].span(),-9223372036854775808);}
"""]
    for n in (0,1,2,3,4,8,16,32,64,96,128,256):
        def test(fn,params,expected):
            out.append(f"#[test]\nfn t_{fn}_{n}(){{assert!({fn}({params})=={expected});}}")
        def span(rows):
            return f"array!{rows}.span()"
        lo=-(1<<31)
        hi=-lo-1
        raw=[(lo,hi,lo),(hi,lo,hi),(hi,lo,0),(lo,0,0)]
        rows=[raw[i%4] if i%8<4 else (17*i,16471*i,hi-1907*i) for i in range(n)]
        test("settle",span(rows),sum(a-b+c for a,b,c in rows))
        test("excessive",span([(a,b) for a,b,_ in rows]),sum(a-b for a,b,_ in rows))
        test("too_wide",span([(a-lo,b-lo) for a,b,_ in rows]),sum(a+b-2*lo for a,b,_ in rows))
        small=[(a%65536-32768,b%65536-32768,c%65536) for a,b,c in rows]
        pairs=[(a,b) for a,b,c in small]
        costs=[(a+32768,b+32768,c) for a,b,c in small]
        test("loads",span(costs),sum(a+b+c for a,b,c in costs))
        total=sum(a-b for a,b in pairs)
        test("net",span(small),(total,2*sum(c for _,_,c in small)))
        test("opening",span(pairs)+",17",total+17)
        test("choose",span(pairs),sum(a-(b if a<b else 0) for a,b in pairs))
        xs=span([a for a,b in pairs])
        ys=span([b for a,b in pairs])
        test("frame",xs+","+ys,total)
        if n:
            miss=span([b for a,b in pairs[:-1]])
            out.append(f"#[test]\n#[should_panic(expected: ('Index out of bounds',))]\nfn short_{n}(){{frame({xs},{miss});}}")
        past=0
        prefixes=[]
        for a,b in pairs:
            prefixes.append(past+a)
            past+=a-b
        test("snapshots",span(pairs),f"({total},array!{prefixes})")
        test("audited",span(pairs),f"({total},array!{[b for a,b in pairs]})")
    return "\n".join(out)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
