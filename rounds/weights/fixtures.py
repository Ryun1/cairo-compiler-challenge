"""Vary input reuse, failed evaluations, live intermediate values and target widths."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench

# A negative index denotes subtraction. Source identities, not equal test
# values, decide whether merging is legal.
PLANS={
    "single":[1],
    "pair":[1,1],
    "triple":[1,1,1],
    "debited":[-2,-2,-2,-2],
    "canceled":[1,2,-2,-1],
    "interleaved":[1,2,-1,3,2,-3,2,1],
    "negative":[1,-2,-2,3,-2,3,-2,3,-2],
    "maximum":[1,1,2,-3]*4,
    "excluded":[1,1,2,-3]*4+[1],
    "distinct":[1,2,3],
    "logged":[1,2,-2,-1,3,3,3,3],
    "live":[1,2,-2,-1,3,3,3,3],
    "fallible":[1,2,-2,-1,3,3,3,3],
    "wide":[1,1,2,-3]*4,
    "unproved":[1,1,-1,-1],
    "unsigned":[1,2,1,2,3,1,1,1],
}


def source():
    output=[]
    for name,ops in PLANS.items():
        signed=name!="unsigned"
        ty="i32" if name in ("wide","unproved") else ("i16" if signed else "u16")
        total="i128" if name=="wide" else ("i64" if signed else "u64")
        ret={"logged":f"({total},Array<{ty}>)","live":f"({total},Array<{total}>)"}.get(name,total)
        statements=[f"let mut s=0_{total};let mut i=0;"]
        if ret!=total:
            statements.append("let mut log=array![];")
        statements.extend(["while i<xs.len(){","let (x,y,z)=*xs.at(i);let _=(x,y,z);"])
        for j,term in enumerate(ops):
            var="xyz"[abs(term)-1]
            statements.append("s"+("+" if term>0 else "-")+"="+var+".into();")
            if j==0:
                if name=="logged":
                    statements.append("log.append(x);")
                if name=="live":
                    statements.append("log.append(s);")
                if name=="fallible":
                    statements.append("if y==0 {panic_with_felt252('fee');}")
        statements.append("i+=1;};")
        statements.append("s" if ret==total else "(s,log)")
        output.append(f"#[inline(never)]\nfn {name}(xs:Span<({ty},{ty},{ty})>)->{ret} {{"+''.join(statements)+"}")
        for n in (0,1,2,3,4,8,16,32,64,128,256):
            h=1<<(int(ty[1:])-1)
            lo,hi=(-h,h-1) if signed else (0,2*h-1)
            rows=[(lo,hi,1),(hi,lo,lo),(1,2,hi),(0,3,0)]
            rows=[rows[j%4] for j in range(n)]
            acc=0
            history=[]
            for xyz in rows:
                if name=="logged":
                    history.append(xyz[0])
                if name=="live":
                    history.append(acc+xyz[0])
                acc+=sum(xyz[abs(op)-1]*(1 if op>0 else -1) for op in ops)
            result=str(acc) if ret==total else f"({acc},array!{history})"
            output.append(f"#[test]\nfn case_{name}_{n}(){{assert!({name}(array!{rows}.span())=={result});}}")
            if name=="fallible":
                output.append(f"""#[test]
#[should_panic(expected: ('fee',))]
fn case_failure_{n}(){{fallible(array!{rows+[(lo,0,hi)]}.span());}}""")
    return "\n".join(output)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
