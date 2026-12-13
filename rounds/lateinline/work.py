"""Typed helper and consumer probes with an ordered integer oracle."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def definition(k,policy):
    s,t=f"i{k//2}",f"i{k}"
    directive="" if policy=="default" else f"#[inline({policy})]"
    return f"""{directive}
fn terms(x:{t},y:{t},u:{t},v:{t})->({t},{t},{t}){{
    (x*y-u*v,x*u-y*v,x*y-u*v+u*v)
}}
{directive}
fn unit_cost(x:{t},y:{t},u:{t},v:{t})->{t}{{
    x*y-u*v
}}
#[inline(never)]
pub fn settlement(b:{t},a:{s},c:{s},d:{s},e:{s},side:bool)->({t},{t},{t}){{
    let (m,n,j)=terms(a.into(),c.into(),d.into(),e.into());
    let booked=b+if side {{m}} else {{n}};
    let mark=b+j;
    (booked-mark,booked,mark)
}}
#[inline(never)]
pub fn spread(a:{s},c:{s},d:{s},e:{s})->{t}{{
    unit_cost(a.into(),c.into(),d.into(),e.into())
}}
#[inline(never)]
pub fn repeated(a:{s},c:{s},d:{s},e:{s})->({t},{t},{t},{t}){{
    let x:{t}=a.into(); let y:{t}=c.into();
    let u:{t}=d.into(); let v:{t}=e.into();
    (unit_cost(x,y,u,v),unit_cost(y,x,v,u),unit_cost(x,v,u,y),unit_cost(u,v,x,y))
}}
#[inline(never)]
pub fn drops(a:{s},c:{s},d:{s},e:{s})->{t}{{
    let x:{t}=a.into(); let y:{t}=c.into();
    let u:{t}=d.into(); let v:{t}=e.into();
    let _=x*y-u*v;
    let _=u*v+x;
    let _=x*u;
    y*v
}}
#[inline(never)]
pub fn may_fail(x:{t},y:{t})->{t}{{
    let _=x*y;
    let _=x-y;
    y
}}
#[inline(never)]
pub fn logged(a:{s},c:{s},d:{s},e:{s})->(Array<{t}>,{t}){{
    let x:{t}=a.into(); let y:{t}=c.into();
    let u:{t}=d.into(); let v:{t}=e.into();
    let mut log=array![x*y];
    log.append(u*v);
    log.append(x*y-u*v);
    (log,x*y+u)
}}
"""


def source():
    chunks=[]
    def test(name,expr,result,error=None):
        chunks.append("#[test]")
        if error:
            chunks.append(f"#[should_panic(expected: ('{error}',))]")
            body=expr+";"
        else:
            body=f"assert!({expr}=={result});"
        chunks.append(f"fn {name}(){{{body}}}")
    for k in (16,32,64,128):
        lo=-(1<<(k-1))
        hi=-lo-1
        f=-(1<<(k//2-1))
        g=-f-1
        for policy in ("default","always","never"):
            tag=f"p_{k}_{policy}"
            chunks.append(f"mod {tag} {{"+definition(k,policy)+"}")
            for j,(x,y,u,v) in enumerate([(3,7,-9,5),(0,0,0,0),(1,1,-1,-1),
                (f,f,g,f),(g,f,f,f),(f,g,f,g),(g,g,g,g),(-3,0,1,2)]):
                args=f"{x},{y},{u},{v}"
                m,n,z=x*y-u*v,x*u-y*v,x*y
                test(f"spread_{tag}_{j}",f"{tag}::spread({args})",m)
                test(f"repeated_{tag}_{j}",f"{tag}::repeated({args})",(m,m,x*v-u*y,-m))
                test(f"drops_{tag}_{j}",f"{tag}::drops({args})",y*v)
                test(f"logged_{tag}_{j}",f"{tag}::logged({args})",f"(array![{z},{u*v},{m}],{z+u})")
                for i,b in enumerate((lo,hi,100)):
                    for side in (False,True):
                        p=b+(m if side else n)
                        q=b+z
                        delta=p-q
                        err=None
                        for value,op in ((p,"add"),(q,"add"),(delta,"sub")):
                            if not lo<=value<=hi:
                                err=f"i{k}_{op} "+("Overflow" if value>hi else "Underflow")
                                break
                        name=f"settle_{tag}_{j}_{i}_{int(side)}"
                        test(name,f"{tag}::settlement({b},{args},{str(side).lower()})",(delta,p,q),err)
            test(f"live_{tag}",f"{tag}::may_fail(2,4)",4)
            test(f"sub_{tag}",f"{tag}::may_fail({lo},1)",0,f"i{k}_sub Underflow")
    chunks.append("""#[inline(never)]
fn account(mut values:Span<(i64,i64,i64,i64)>)->i128 {
    let mut sum=0;
    while let Some(group)=values.pop_front() {
        let (a,b,c,d)=*group;
        let (_,total,_)=p_128_default::settlement(sum,a,b,c,d,true);
        sum=total;
    };
    sum
}""")
    for n in (0,1,2,8,32,96,256):
        rows=[(i-71,17-i,i+20,i) for i in range(n)]
        test(f"account_{n}",f"account(array!{rows}.span())",sum(a*b-c*d for a,b,c,d in rows))
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
