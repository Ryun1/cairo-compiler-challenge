"""Every source prefix is checked independently with Python integers."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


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
        t=f"i{k}"
        s=f"i{k//2}"
        rad=1<<(k//2-1)
        low=-(1<<(k-1))
        high=-low-1
        for sign in (1,-1):
            op,kind=("+","add") if sign>0 else ("-","sub")
            for tag,row in [
                ("bridge",[rad,"a",rad]),
                ("shrink",[1-rad,"a",1-rad]),
                ("early",[rad-1,"a",rad]),
                ("late",[rad,"a",rad-1]),
                ("canceled",[rad,"a",-rad]),
                ("plateau",[rad,"a",rad,rad,"b",rad]),
                ("separate",["a","b","a"]),
                ("same2",["a"]*2),("same3",["a"]*3),("same8",["a"]*8),
                ("same32",["a"]*32),("fixed",[2,7,3,5]),
            ]:
                name=f"{kind}_{tag}_{t}"
                body="v"+"".join(op+"("+str(x)+")" for x in row)
                slots=[x for x in ["a","b"] if x in row]
                args="".join(f",{x}:{s}" for x in slots)
                casts="".join(f"let {x}:{t}={x}.into();" for x in slots)
                chunks.append(f"#[inline(never)]\nfn {name}(v:{t}{args})->{t}{{{casts}{body}}}")
                trials=[(0,0,1),(-41,-rad,rad-1),(53,rad-1,-rad),
                        (high,1,-1),(low,-1,1),(high,-rad,0),(low,rad-1,0),
                        (high-rad+1,-rad,-rad),(low+rad-1,-rad,rad-1),
                        (high-1,1,-1),(low+1,-1,1)]
                for j,(v,a,b) in enumerate(trials):
                    result=v
                    err=None
                    env={"a":a,"b":b}
                    for x in row:
                        result+=sign*env.get(x,x)
                        if not low<=result<=high:
                            err=t+"_"+kind+(" Overflow" if result>high else " Underflow")
                            break
                    params="".join(","+str(env[x]) for x in slots)
                    test(f"t_{name}_{j}",f"{name}({v}{params})",result,err)
    chunks.append("""#[inline(never)]
fn observed(v:i128, d:i64)->i128 {
    let x:i128=d.into(); let b=v+x;
    if b==7 {panic_with_felt252('observed');} b+x+x
}
#[inline(never)]
fn live(v:i128,d:i64)->(i128,i128) {
    let x:i128=d.into();let b=v+x;
    (b,b+x+x)
}
#[inline(never)]
fn payroll(mut opening:i128,mut rows:Span<(i64,i64)>)->i128 {
    while let Some(row)=rows.pop_front() {
        let (rate,delta)=*row;
        opening=add_same8_i128(opening,rate);
        opening=add_bridge_i128(opening,delta);
    };
    opening
}""")
    test("halt","observed(5,2)",None,"observed")
    test("resume","observed(4,2)",10)
    test("live_pair","live(7,-2)",(5,1))
    for n in (0,1,2,8,32,96,256):
        rows=[(i-74,17-i) for i in range(n)]
        expected=-27+sum(8*rate+(1<<64)+delta for rate,delta in rows)
        test(f"payroll_{n}",f"payroll(-27,array!{rows}.span())",expected)
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
