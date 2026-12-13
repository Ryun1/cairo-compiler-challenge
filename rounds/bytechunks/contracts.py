"""Independent ABI buffers enter through the actual generated external wrappers."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from cases import HERE,bench,wire


def source():
    code=[(HERE/"contract.cairo").read_text()]
    def test(label,entry,raw,result):
        code.append(f"""
#[test]
fn {label}() {{
    let frame = array!{raw};
    let got = Packet::__external::{entry}(frame.span());
    assert!(got == array!{result}.span());
}}""")
    for n in [0,1,15,16,17,30,31,32,62,63,96,310,1024,3100]:
        payload=bytes((i*121+17)%256 for i in range(n))
        raw=wire(payload)
        test(f"inspect_{n}","inspect",raw,[sum(payload),*raw])
        test(f"equal_{n}","same",raw+raw,[1])
        test(f"longer_{n}","same",raw+wire(payload+b"\x02"),[0])
        if n:
            for label,k in (("head",0),("middle",n//2),("tail",n-1)):
                other=bytearray(payload)
                other[k]^=1
                test(f"{label}_{n}","same",raw+wire(other),[0])
    return "\n".join(code)


def class_info(root,folder):
    binary=root/"target/release/starknet-compile"
    out=folder/"class.json"
    subprocess.run([binary,"-s",HERE/"contract.cairo",out],cwd=root,env=bench.ENV,
                   check=True,timeout=180)
    obj=json.loads(out.read_text())
    return dict(tool=bench.digest(binary),digest=bench.digest(out),
                words=len(obj["sierra_program"]),abi=obj["abi"],
                selectors={k:[e["selector"] for e in v] for k,v in obj["entry_points_by_type"].items()})


def measure(candidate):
    trees={"A":bench.WORK/"spectrum","B":bench.WORK/candidate}
    tools={a:t/"target/release/cairo-test" for a,t in trees.items()}
    def pins():
        return {a:dict(**bench.revision(t),binary=bench.digest(tools[a])) for a,t in trees.items()}
    data=dict(machine=bench.host(),samples=[],revisions=pins(),classes={})
    with tempfile.TemporaryDirectory(dir=bench.WORK) as tmp:
        path=Path(tmp)/"contract.cairo"
        path.write_text(source())
        data["source"]=bench.digest(path)
        for arm,root in trees.items():
            data["classes"][arm]=class_info(root,Path(tmp))
        for arm in "ABBA":
            text=subprocess.check_output([tools[arm],"--starknet","--print-resource-usage","-s",path],
                    cwd=trees[arm],env=bench.ENV,text=True,timeout=300)
            vm=bench.parse(text,source().count("#[test]"))
            data["samples"].append(dict(arm=arm,vm=vm))
            print(arm,len(vm),flush=True)
    assert data["revisions"]==pins()
    for key in ("abi","selectors"):
        assert data["classes"]["A"][key]==data["classes"]["B"][key]
    bench.verify(data)
    return data


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--candidate",default="elisionrun/bytechunks")
    args=p.parse_args()
    report=measure(args.candidate)
    with args.output.open("x") as out:
        json.dump(report,out,sort_keys=True,indent=2)
        out.write("\n")
