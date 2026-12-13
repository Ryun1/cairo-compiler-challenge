"""Keep class selection separate from the plain CLI's all-root compilation."""
from pathlib import Path
import hashlib
import json
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"translation"))
import capture

A="spectrum"
B="signedparams"


def sources():
    cases={}
    for k,w in [(32,8),(64,16),(128,32)]:
        out="("+",".join([f"i{k}"]*6)+")"
        f=f"""pub fn terms(a:i{k},b:i{k},c:i{k},d:i{k})->{out} {{
            (a*b-c*d,a+b+c+d,b*c-a*d,b*d-c*a,a*b-c*d+c*d,a*c+b*d)
        }}"""
        caller=f"""pub fn apply(a:i{w},b:i{w},c:i{w},d:i{w})->{out} {{
            terms(a.into(),b.into(),c.into(),d.into())
        }}"""
        module="mod helper {\n"+f+"\n}\nuse helper::terms;\n"
        wide=f"""pub fn original(a:i{k},b:i{k},c:i{k},d:i{k})->{out} {{
            terms(a,b,c,d)
        }}"""
        cases[f"root_{k}"]=f+"\n"+caller+"\n"
        cases[f"nested_{k}"]=module+caller+"\n"
        cases[f"mixed_{k}"]=module+caller+"\n"+wide+"\n"
        cases[f"control_{k}"]="#[inline(never)]\n"+f+"\n"+caller+"\n"
    return cases


def build(pins):
    # The original capture harness uses fixed aliases internally. Here name the
    # trees explicitly while retaining dual assembly and deterministic samples.
    trees={a:capture.WORK/t for a,t in zip("AB",(A,B))}
    def revisions():
        return {a:dict(**capture.revision(t),frontend=capture.digest(t/"target/release/cairo-compile"),
                       backend=capture.digest(t/"target/release/sierra-compile")) for a,t in trees.items()}
    with tempfile.TemporaryDirectory(dir=capture.WORK) as tmp:
        root=Path(tmp)
        data=dict(machine=capture.host(),programs={},samples=[],inputs=sources(),revisions=revisions(),
                  deps={k:capture.link(v,root/k) for k,v in trees.items()})
        for arm in "ABBA":
            t=trees[arm]
            assert data["revisions"][arm]["commit"]==pins[t.name]
            result={n:capture.compile_one(t,root/arm,root,n,source) for n,source in sources().items()}
            assert result==data["programs"].setdefault(arm,result)
            data["samples"].append([arm,hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()])
        assert revisions()==data["revisions"]
        return data


def review(images,pins):
    assert images["inputs"]==sources()
    for arm,key in zip("AB",(A,B)):
        assert images["revisions"][arm]["commit"]==pins[key]
        assert images["programs"][arm].keys()==sources().keys()
    assert images["samples"]==[[a,hashlib.sha256(json.dumps(images["programs"][a],sort_keys=True).encode()).hexdigest()] for a in "ABBA"]
    for n in sources():
        a,b=[images["programs"][arm][n] for arm in "AB"]
        print(n,len(a["words"]),len(b["words"]))
        if n.startswith("control_"):
            assert a["words"]==b["words"] and a["hints"]==b["hints"]


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    pins={A:"c06331688d5c1b677c9b4969c330dbb34461ab03",B:sys.argv[1]}
    images=build(pins)
    with Path(sys.argv[2]).open("x") as f:
        json.dump(images,f,sort_keys=True,indent=2)
        f.write("\n")
    review(images,pins)
