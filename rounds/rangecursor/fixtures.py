"""Indexed reads with effects, shifted or skipped reads, short inputs and aliases."""
from pathlib import Path
import sys
import runpy

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def examples():
    for n in (0,1,2,3,4,8,16,32,64,96,128,256):
        xs=list(range(n))
        a=[i+9 for i in xs]
        b=[i*17+21 for i in xs]
        rows=list(zip(xs,b))
        yield "pairs",[a,b,n],list(zip(a,b,xs))
        yield "values",[rows,n],[x+y for x,y in rows]
        yield "section",[xs,2,n],xs[2:n]
        yield "section",[xs,1,n],xs[1:n]
        yield "section",[xs,n,0],[]
        yield "skip",[xs,n],xs[1:n]
        yield "offset",[xs,max(n-1,0)],xs[1:n]
        yield "length",[xs,n],[n-i for i in xs]
        yield "alias",[xs,n],[j for i in xs for j in (i,0)]
        yield "terminal",[xs,n+1],xs
        yield "terminal",[xs,max(n-1,0)],xs[:max(n-1,0)]
        yield "pairs",[a+[7],b,n+1],"left"
        yield "pairs",[a,b+[3],n+1],"Index out of bounds"
        yield "pairs",[a+[0],b+[3],n+1],"right"
        yield "pairs",[a+[0],b,n+1],"Index out of bounds"
        yield "values",[rows+[(1,(1<<64)-1)],n+1],"u64_add Overflow"
        yield "values",[rows,n+1],"Index out of bounds"


def source():
    parts=[(HERE/"reads.cairo").read_text()]
    for j,(method,args,want) in enumerate(examples()):
        values=",".join("array!"+str(x)+".span()" if isinstance(x,list) else str(x) for x in args)
        call=f"{method}({values})"
        error=isinstance(want,str)
        marker=f"#[should_panic(expected: ('{want}',))]\n" if error else ""
        check=f"{call};" if error else f"assert!({call}==array!{want});"
        parts.append(f"#[test]\n{marker}fn test_{method}_{j}(){{{check}}}")
    return "\n".join(parts)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
