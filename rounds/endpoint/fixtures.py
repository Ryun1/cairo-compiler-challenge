"""Exercise wrapped outputs, both first failures, widened products and unit offsets."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    parts=["use core::num::traits::{OverflowingAdd,OverflowingSub};"]
    def example(name,call,result,panic=None):
        if panic is not None:
            test=f"#[should_panic(expected: ('{panic}',))]\nfn {name}() {{ {call}; }}"
        else:
            test=f"fn {name}() {{ assert!({call}=={result}); }}"
        parts.append("#[test]\n"+test)

    for k in (8,16,32,64,128):
        lo=-(1<<(k-1))
        hi=-lo-1
        t=f"i{k}"

        def outcome(x):
            ok=lo<=x<=hi
            return f"({lo+(x-lo)%(1<<k)},{str(not ok).lower()})"

        for op in ("add","sub"):
            for offset in (-2,-1,1,2):
                name=f"{op}_{'n' if offset<0 else 'p'}{abs(offset)}_{t}"
                parts.append(f"""#[inline(never)]
fn {name}(x:{t})->({t},bool) {{ x.overflowing_{op}({offset}) }}""")
                for j,x in enumerate((lo,lo+1,-1,0,1,hi-1,hi)):
                    v=x+offset if op=="add" else x-offset
                    example(f"t_{name}_{j}",f"{name}({x})",outcome(v))
        parts.append(f"""#[inline(never)]
fn both_{t}(x:{t},y:{t},p:bool)->({t},{t}) {{
    let a=x+1;
    if p {{panic_with_felt252('middle');}}
    (a,y-1)
}}""")
        for j,(x,y,p) in enumerate(((hi,lo,True),(hi,lo,False),(hi-1,lo,True),(hi-1,lo,False),
                                    (0,1,False),(lo,hi,False),(lo,lo+1,False))):
            error=f"{t}_add Overflow" if x==hi else "middle" if p else f"{t}_sub Underflow" if y==lo else None
            example(f"t_both_{t}_{j}",f"both_{t}({x},{y},{str(p).lower()})",(x+1,y-1),error)
        if k==8:
            continue
        s=f"i{k//2}"
        l=-(1<<(k//2-1))
        h=-l-1
        parts.append(f"""#[inline(never)]
fn dot_{t}(a:{s},b:{s},c:{s},d:{s})->({t},bool) {{
    let x:{t}=a.into();let y:{t}=b.into();let u:{t}=c.into();let v:{t}=d.into();
    (x*y).overflowing_add(u*v)
}}""")
        for j,(a,b,c,d) in enumerate(((l,l,l,l),(l,h,l,l),(l,h,l,h),(h,h,h,h),(h,l,h,h),
                                      (l,l,l,l+1),(l,l,l+1,l),(l+1,l,l,l),(l,l+1,l,l),(0,1,0,1))):
            example(f"t_dot_{t}_{j}",f"dot_{t}({a},{b},{c},{d})",outcome(a*b+c*d))
    parts.append("""#[inline(never)]
fn rows(mut items:Span<(i64,i64,i64,i64)>)->Array<(i128,bool)> {
    let mut history=array![];
    while let Some(item)=items.pop_front() {
        let (a,b,c,d)=*item;
        history.append(dot_i128(a,b,c,d));
    };
    history
}""")
    for n in (0,1,2,8,32,96,256):
        values=[(l,l,l,l) if i%11==0 else (i*7-333,i-97,i+11,i*113) for i in range(n)]
        results=','.join(outcome(a*b+c*d) for a,b,c,d in values)
        parts.append(f"#[inline(never)]\nfn expected_{n}()->Array<(i128,bool)> {{array![{results}]}}")
        example(f"batch_{n}",f"rows(array!{values}.span())",f"expected_{n}()")
    return "\n".join(parts)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
