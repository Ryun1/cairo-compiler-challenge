"""Measure independent sibling loops, shared state and failure order."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def examples():
    miss="Index out of bounds"
    for n in (0,1,2,3,4,5,7,12,16,32,64,128,256):
        xs=[(i*65531 + 123) % 65536 for i in range(n)]
        ys=[32767-i*83 for i in range(n)]
        m=n//2
        yield "bill",[xs,ys,n,n],(sum(xs),-sum(ys))
        yield "bill",[xs,ys,m,n],(sum(xs[:m]),-sum(ys))
        yield "bill",[xs,ys,n+1,n],miss
        yield "bill",[xs,ys,m,n+1],miss
        yield "copy",[xs,1,m,n],xs[1:m]+xs
        yield "copy",[xs+[4,9],n+1,n+2,n+2],[9]+xs
        yield "copy",[xs,1,n+2,n],miss
        yield "copy",[xs,n,0,n+1],miss
        yield "append",[xs,n,m],sum(xs)+sum(xs[:m])
        yield "append",[xs+[4],n+2,n+2],"first"
        yield "append",[xs+[5],n,n+2],"second"
        yield "append",[xs+[4],n,n+2],miss
        yield "debit",[xs,m,n,2*sum(xs)],sum(xs[m:])
        yield "debit",[xs+[4],n,n+1,2*sum(xs)],"u64_sub Overflow"
        yield "serial",[xs,m,n],xs
        yield "serial",[xs,n,m],xs
        yield "serial",[xs,n,n+1],miss
        if n<=32:
            yield "nested",[xs,n],sum(sum(xs[:i]) for i in range(n))


def source():
    parts=[(HERE/"inputs.cairo").read_text()]
    for j,(method,args,want) in enumerate(examples()):
        values=",".join("array!"+str(x)+".span()" if isinstance(x,list) else str(x) for x in args)
        call=f"{method}({values})"
        error=isinstance(want,str)
        marker=f"#[should_panic(expected: ('{want}',))]\n" if error else ""
        expect=("array!" if isinstance(want,list) else "")+str(want)
        check=f"{call};" if error else f"assert!({call}=={expect});"
        parts.append(f"#[test]\n{marker}fn test_{method}_{j}(){{{check}}}")
    return "\n".join(parts)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
