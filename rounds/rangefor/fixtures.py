"""Finite arithmetic, iterator failures and side effects, with host integer oracles."""
from pathlib import Path
import sys
import runpy

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench

base_source=runpy.run_path(str(HERE.parent/"charges/fixtures.py"))["source"]

def source():
    previous=base_source()
    rewritten=previous.replace("let mut i = 0;","").replace("let mut i=0;","")
    for span in ("entries","items","xs"):
        for guard in (f"while i < {span}.len()",f"while i<{span}.len()"):
            rewritten=rewritten.replace(guard,f"for i in 0..{span}.len()")
    rewritten=rewritten.replace("i += 1;","").replace("i+=1;","")
    if "while" in rewritten or "i +=" in rewritten:
        raise ValueError("Unexpected source")
    chunks=[rewritten,(HERE/"controls.cairo").read_text()]
    for signed in (False,True):
        for bits in (8,16,32,64,128):
            lo=-(1<<(bits-1)) if signed else 0
            hi=lo+(1<<bits)-1
            ty=("i" if signed else "u")+str(bits)
            out=ty[0]+("64" if bits<64 else "128")
            name="sum_"+ty
            term="x.into()" if bits<128 else "x"
            chunks.append(f"""
#[inline(never)]
fn {name}(a:{ty},b:{ty})->{out} {{
    let mut result=0_{out};
    for x in a..b {{ result+={term}; }}
    result
}}""")
            intervals=[(lo,lo),(hi,lo),(hi,hi),(0,0),(0,1),(0,77),(3,125),(17,18)]
            if bits<128:
                intervals.extend([(hi-16,hi),(lo,lo+17)])
            if signed:
                intervals.extend([(-7,7),(-11,-3),(-95,98)])
            if bits==8:
                intervals.append((lo,hi))
            for j,(a,b) in enumerate(intervals):
                expected=sum(range(a,b))
                chunks.append(f"#[test]\nfn probe_{ty}_{j}(){{assert!({name}({a},{b})=={expected});}}")
    return "\n".join(chunks)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
