"""ABI and byte-view checks, using the same release compiler binaries."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME.parent))
import cases
import contracts
from cases import bench,wire
BASE="elisionrun/bytechunks"
INITIAL="elisionrun/suffix"
FINAL="elisionrun/aligned"


def window():
    code=[(HOME/"window.cairo").read_text()]
    def test(name,l,r,a,b,c,d):
        frame=wire(l)+wire(r)+[a,b,c,d]
        expected=[0,int(l[a:b]==r[c:d])] if 0<=a<=b<=len(l) and 0<=c<=d<=len(r) else [1]
        code.append(f"""
#[test]
fn {name}() {{
    let frame=array!{frame};
    let answer=Window::__external::equal(frame.span());
    assert!(answer==array!{expected}.span());
}}""")
    for offset in range(31):
        data=bytes((i*37+offset)%256 for i in range(100))
        left=bytes([0])*offset+data+b'xxx'
        right=bytes([1])*offset+data+b'yyy'
        n=30-offset
        # The entire range lies in the remainder word of the resulting view.
        test(f"partial_{offset}",left,right,offset,offset+n,offset,offset+n)
        # Vary the final length independently of the first offset.
        n=62+(offset*17%31)-offset
        test(f"offset_{offset}",left,right,offset,offset+n,offset,offset+n)
        k=[0,n//2,n-1][offset%3]
        bad=bytearray(right)
        bad[k+offset]^=1
        test(f"mismatch_{offset}",left,bytes(bad),offset,offset+n,offset,offset+n)
    for n in [0,1,15,16,17,30,31,32,96,310,1024,3100]:
        body=bytes((i*197+15)%256 for i in range(n))
        left=b'left'+body+b'a'
        right=b'next'+body+b'b'
        test(f"aligned_{n}",left,right,4,n+4,4,n+4)
        test(f"different_{n}",left,right,4,n+4,3,n+3)
        test(f"shift_{n}",left,right[1:],4,n+4,3,n+3)
        test(f"longer_{n}",left,right,4,n+4,4,n+5)
        if n:
            bad=bytearray(right)
            bad[n+3]^=1
            test(f"tail_{n}",left,bytes(bad),4,n+4,4,n+4)
    for i,(a,b,c,d) in enumerate(((1,0,0,1),(0,2,0,1),(0,1,0,2),(0,0,2,2),
                                   (0,1,1,0),(0,1,0,2**32-1),(0,0,1,1))):
        test(f"invalid_{i}",b'a',b'b',a,b,c,d)
    return "\n".join(code)


def malformed():
    # Intentionally violate append_word's input precondition to check that
    # hidden bits do not create a new observable comparison result.
    code=[(HOME.parent/"stream.cairo").read_text()]
    for i in range(1,31):
        limit=256**i
        hidden=(2**251+17*2**192 if i%2 else 255*limit+1)
        for j,canonical in enumerate((hidden%limit,(hidden%limit)^1)):
            code.append(f"""
#[test]
fn hidden_{i}_{j}() {{
    let mut a:ByteArray="";
    let mut b:ByteArray="";
    a.append_word({hidden},{i});
    b.append_word({canonical},{i});
    assert!(same(a.span(),b.span())=={str(j==0).lower()});
}}""")
    return "\n".join(code)


def source(tag):
    return {"abi":contracts.source,"window":window,"malformed":malformed}[tag]()


def info(tree,path,workspace):
    binary=tree/"target/release/starknet-compile"
    out=workspace/"class.json"
    subprocess.run([binary,"-s",path,out],cwd=tree,env=bench.ENV,check=True,timeout=180)
    obj=json.loads(out.read_text())
    return dict(tool=bench.digest(binary),digest=bench.digest(out),
                words=len(obj["sierra_program"]),abi=obj["abi"],
                selectors={k:[e["selector"] for e in v] for k,v in obj["entry_points_by_type"].items()})


def run(tag,candidate,baseline=BASE):
    trees={"A":bench.WORK/baseline,"B":bench.WORK/candidate}
    tools={a:t/"target/release/cairo-test" for a,t in trees.items()}
    def pins():
        return {a:dict(**bench.revision(t),binary=bench.digest(tools[a])) for a,t in trees.items()}
    report=dict(machine=bench.host(),samples=[],revisions=pins())
    with tempfile.TemporaryDirectory(dir=bench.WORK) as td:
        name=tag if tag!="abi" else "contract"
        path=Path(td)/(name+".cairo")
        text=source(tag)
        path.write_text(text)
        report["source"]=bench.digest(path)
        flags=[]
        if tag!="malformed":
            flags=["--starknet"]
            entry=(HOME/"window.cairo" if tag=="window" else HOME.parent/"contract.cairo")
            cl=report["classes"]={a:info(tree,entry,Path(td)) for a,tree in trees.items()}
            for key in ("abi","selectors","tool"):
                assert cl["A"][key]==cl["B"][key]
        for a in "ABBA":
            raw=subprocess.check_output([tools[a],*flags,"--print-resource-usage","-s",path],
                                        cwd=trees[a],env=bench.ENV,text=True,timeout=420)
            vm=bench.parse(raw,text.count("#[test]"))
            report["samples"].append(dict(arm=a,vm=vm))
            print(a,len(vm),flush=True)
    assert pins()==report["revisions"]
    bench.verify(report)
    return report


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    p=argparse.ArgumentParser()
    p.add_argument("tag",choices=["abi","window","malformed"])
    p.add_argument("output",type=Path)
    p.add_argument("--baseline",default=BASE)
    p.add_argument("--candidate",default=FINAL)
    args=p.parse_args()
    if args.output.exists():
        raise ValueError("Use a new output path")
    result=run(args.tag,args.candidate,args.baseline)
    with args.output.open("x") as out:
        json.dump(result,out,sort_keys=True,indent=2)
        out.write("\n")
