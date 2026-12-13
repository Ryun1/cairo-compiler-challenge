"""Exhaust all ordered offset pairs and challenge the 15-byte shift."""
import argparse
import json
from pathlib import Path
import sys
import subprocess
import tempfile

HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME.parent/"suffix"))
import suite
from suite import bench,cases,wire

BASE="elisionrun/aligned"
FINAL="elisionrun/rotate"


def adversarial():
    code=[(suite.HOME/"window.cairo").read_text()]
    def check(name,k,l,payload,change=None,fill=0):
        other=bytearray(payload)
        if change is not None:
            other[change]^=255
        n=len(payload)
        # Prefix and suffix bytes are deliberately different.
        x=bytes([fill])*k+payload+b'\xbb'*33
        y=bytes([255-fill])*l+bytes(other)+b'\xaa'*39
        frame=wire(x)+wire(y)+[k,k+n,l,l+n]
        expected=int(x[k:k+n]==y[l:l+n])
        code.append(f"""
#[test]
fn {name}() {{
    let frame=array!{frame};
    let got=Window::__external::equal(frame.span());
    assert!(got==array![0,{expected}].span());
}}""")

    # Every ordered pair of distinct offsets, with and without a
    # difference. Include first, last and inner joins. Vary the final
    # alignment independently of the starting offset.
    for k in range(31):
        for l in range(31):
            if k==l:
                continue
            n=62+((k*13+l*7)%31)
            blob=bytes((i*131+k*43+l)%256 for i in range(n))
            check(f"equal_{k}_{l}",k,l,blob)
            at=(0,30-k,31-k,30-l,31-l,n//2,n-1)[(k+3*l)%7]
            check(f"bad_{k}_{l}",k,l,blob,at,255)

    for k,l in ((0,15),(15,0),(0,16),(16,0),(15,30),(30,15),
                (14,30),(30,14),(1,30),(30,1),(0,30),(30,0)):
        for n in (1,15,16,17,30,31,32,46,47,48,61,62,63,310):
            for fill in (0,255):
                check(f"extreme_{k}_{l}_{n}_{fill}",k,l,bytes([fill])*n,None,fill)
    return "\n".join(code)


def hidden():
    # Noncanonical remainders via the documented unchecked append API.
    # Slice to the actual end so the deliberately oversized word survives
    # Get<ByteSpan> and reaches the new normalization code.
    code=[(HOME.parent/"stream.cairo").read_text()]
    prime=2**251+17*2**192+1
    for p in range(1,31):
        for k in (1,15,16,30):
            raw=prime-1 if k in (1,15) else 256**31-1
            first=b'\xff'*31
            target=first[k:]+(raw%256**p).to_bytes(p,'big')
            for j in (0,1):
                other=bytearray(target)
                other[-1]^=j
                values=wire(bytes(other))
                code.append(f"""
#[test]
fn hidden_{p}_{k}_{j}() {{
    let mut left:ByteArray="";
    left.append_word({256**31-1},31);
    left.append_word({raw},{p});
    let mut buf=array!{values}.span();
    let right: ByteArray=Serde::deserialize(ref buf).unwrap();
    let l=left.span()[{k}..{31+p}];
    let r=right.span();
    assert!(same(l,r)=={str(j==0).lower()});
    assert!(same(r,l)=={str(j==0).lower()});
}}""")
    return "\n".join(code)


def source(tag):
    return {"adversarial":adversarial,"hidden":hidden}[tag]()


def chunks(data):
    # Bound peak memory when compiling more than two thousand tests.
    head,*tests=data.split("\n#[test]")
    for i in range(0,len(tests),190):
        yield head+"".join("\n#[test]"+s for s in tests[i:i+190])


def run(tag,candidate,baseline):
    trees={a:bench.WORK/p for a,p in zip("AB",(baseline,candidate))}
    tools={a:t/"target/release/cairo-test" for a,t in trees.items()}
    def pins():
        return {a:dict(**bench.revision(t),binary=bench.digest(tools[a])) for a,t in trees.items()}
    report=dict(machine=bench.host(),samples=[],revisions=pins())
    text=source(tag)
    with tempfile.TemporaryDirectory(dir=bench.WORK) as td:
        path=Path(td)/(tag+".cairo")
        path.write_text(text)
        report["source"]=bench.digest(path)
        flags=[] if tag=="hidden" else ["--starknet"]
        for a in "ABBA":
            vm={}
            for part in chunks(text):
                path.write_text(part)
                raw=subprocess.check_output([tools[a],*flags,"--print-resource-usage","-s",path],
                                            cwd=trees[a],env=bench.ENV,text=True,timeout=300)
                row=bench.parse(raw,part.count("#[test]"))
                assert not row.keys()&vm.keys()
                vm.update(row)
                print(tag,a,len(vm),flush=True)
            assert len(vm)==text.count("#[test]")
            report["samples"].append(dict(arm=a,vm=vm))
    assert report["revisions"]==pins()
    bench.verify(report)
    return report


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    p=argparse.ArgumentParser()
    p.add_argument("tag",choices=["adversarial","hidden"])
    p.add_argument("output",type=Path)
    p.add_argument("--baseline",default=BASE)
    p.add_argument("--candidate",default=FINAL)
    args=p.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh output path")
    result=run(args.tag,args.candidate,args.baseline)
    with args.output.open("x") as out:
        json.dump(result,out,sort_keys=True,separators=(",",":"))
        out.write("\n")
