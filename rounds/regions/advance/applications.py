"""Transfer traversal to polynomial evaluation, filtering, records and search."""
import functools
import operator
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"indexsum"))
import fixtures

P=2**251+17*2**192+1


def source():
    code=[(HERE/"cases.cairo").read_text()]
    for n in (0,1,2,3,8,32,96):
        xs=[(i*37+13)%409 for i in range(n)]
        ys=[(i*17+9)%619 for i in range(n)]
        rows=[f"Record{{code:{x},units:{y},tag:{i}}}" for i,(x,y) in enumerate(zip(xs,ys))]
        poly=0
        state=0
        for i,(x,y) in enumerate(zip(xs,ys)):
            poly=(poly*43+x)%P
            state=((state+x)*y+i)%P
        diff=functools.reduce(operator.xor,xs+ys,0)
        filtered=[i for i,x in enumerate(xs) if x<99]
        arr=f"array!{xs}.span()"
        for name,args,expected in [
            ("polynomial",arr+", 43",f"({poly},{n})"),
            ("filter",arr+", 99",f"array!{filtered}"),
            ("records","array!["+",".join(rows)+"].span()",state),
            ("diff",arr+f", array!{ys}.span()",diff),
            ("search",arr+", 410",n),
        ]:
            code.append(f"#[test]\nfn {name}_{n}(){{assert!(indexed_{name}({args})=={expected});}}")
    return "\n".join(code)+"\n"


fixtures.bench.source=source
if __name__=="__main__":
    fixtures.bench.main()
