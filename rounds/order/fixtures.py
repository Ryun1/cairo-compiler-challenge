"""Use Python integers for the complete outcomes of numeric and eligibility decisions."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    out=["use core::num::traits::{OverflowingAdd, OverflowingSub};"]
    for width in (8,16,32,64,128):
        m=1<<width
        for sign in ("u","i"):
            ty=sign+str(width)
            lo=-m//2 if sign=="i" else 0
            hi=lo+m-1
            rows=[(lo,0,hi),(hi,lo,0),(lo,lo,hi),(lo,hi,hi),(hi,0,lo),
                  (hi,hi,hi),(lo,lo,lo),(hi,hi,lo),(1,0,1),(0,1,0),(0,0,0),(1,2,3),(3,1,2)]
            def add(prefix,body,answer,ret="u8"):
                fn=f"{prefix}_{ty}"
                out.append(f"#[inline(never)]\nfn {fn}(a:{ty},b:{ty},c:{ty})->{ret} {{{body}}}")
                for i,(a,b,c) in enumerate(rows):
                    out.append(f"#[test]\nfn t_{fn}_{i}() {{ assert!({fn}({a},{b},{c})=={answer(a,b,c)}); }}")
            add("sorted","if a>b {return 1;} if b>c {return 2;} if c<a {3} else {4}",
                lambda a,b,c:1 if a>b else 2 if b>c else 3 if c<a else 4)
            add("strict","if a>=b {return 1;} if b>c {return 2;} if a==c {3} else {4}",
                lambda a,b,c:1 if a>=b else 2 if b>c else 3 if a==c else 4)
            add("weak","if a>b {return 1;} if b>c {return 2;} if a==c {3} else {4}",
                lambda a,b,c:1 if a>b else 2 if b>c else 3 if a==c else 4)
            add("mutual","if a<b {return 1;} if b<a {return 2;} if a==b {3} else {4}",
                lambda a,b,c:1 if a<b else 2 if b<a else 3 if a==b else 4)
            add("alias","if a!=b {return 0;} if b>=c {return 1;} if a<c {2} else {3}",
                lambda a,b,c:0 if a!=b else 1 if b>=c else 2 if a<c else 3)
            add("join","let z=if a<b {1_u8} else {2_u8}; if b>c {return z;} if a<c {z+3} else {z+4}",
                lambda a,b,c:(1 if a<b else 2)+(0 if b>c else 3 if a<c else 4))
            add("parallel","if a<=b {if b<=c {return 1;}} else if c<b {return 2;} if c>=a {3} else {4}",
                lambda a,b,c:1 if a<=b<=c else 2 if c<b<a else 3 if c>=a else 4)
            if sign=="u":
                add("wrapped","let (d,f)=a.overflowing_add(b); if f {if d<a {1} else {2}} else if a>d {3} else {4}",
                    lambda a,b,c:1 if a+b>=m and (a+b)%m<a else 2 if a+b>=m else 3 if a>(a+b)%m else 4)
                add("live","if a>b {return c;} if b>c {return b;} c-a",
                    lambda a,b,c:c if a>b else b if b>c else c-a,ty)
                add("borrow","let (d,f)=a.overflowing_sub(b); if f {if a<d {1} else {2}} else if d>a {3} else {4}",
                    lambda a,b,c:1 if a<b and a<(a-b)%m else 2 if a<b else 3 if (a-b)%m>a else 4)
    out.append("""#[inline(never)]
fn available(start:u64, stop:u64, at:u64)->bool {start<=at && at<stop}
#[inline(never)]
fn enroll(mut rows:Span<(u64,u64,u64,u64)>)->u32 {
    let mut eligible=0;
    while let Some(row)=rows.pop_front() {
        let (start,at,expiry,stop)=*row;
        if start>at || at>=expiry || expiry>stop {continue;}
        if start>=stop {panic_with_felt252('window');}
        if at>=stop {panic_with_felt252('late');}
        if available(start,stop,at) {eligible+=1;}
    };
    eligible
}""")
    for n in (0,1,2,8,32,96,256):
        rows=[(i,i+(i%7),i+5,i+(i%13)) for i in range(n)]
        count=sum(a<=b<c<=d and a<d and b<d for a,b,c,d in rows)
        out.append(f"#[test]\nfn bookings_{n}() {{assert!(enroll(array!{rows}.span())=={count});}}")
    return "\n".join(out)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
