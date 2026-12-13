"""Check both the direct arity and cumulative expansion gates on shared inputs."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

from bench_products import HERE, WORK, ENV, digest, revision


def source(n, shared):
    s = (HERE/"fixed.cairo").read_text()
    if shared:
        # Each of the n children costs one slot for the child and two for
        # its repeated fields. There are just two distinct input pairs.
        args = ", ".join(("l","r")[i%2] for i in range(n))
        s = s.replace("    sums_fixed(", """    let l:(u64,u64) = (a.into(), b.into());
    let r:(u64,u64) = (c.into(), d.into());
    sums_fixed(""")
        shape, pattern = f"[(u64,u64); {n}]", "[(a,b),(c,d)" + ",_"*(n-2) + "]"
    else:
        args = ", ".join("abcd"[i%4]+".into()" for i in range(n))
        shape, pattern = f"[u64; {n}]", "[a,b,c,d" + ",_"*(n-4) + "]"
    return (s.replace("[a.into(), b.into(), c.into(), d.into()]", "["+args+"]")
            .replace("[u64; 4]",shape).replace("[a,b,c,d]",pattern))


def sources():
    return {str(n): source(n, n<32) for n in (21,22,64,65)}


def review(data):
    assert data["local"] == digest(Path(__file__)) and data["sources"] == sources()
    assert set(data["programs"]) == {"A","B"}
    a,b = (data["programs"][k] for k in "AB")
    assert set(a) == set(b) == set(sources())
    for n in sources():
        assert a[n]["entry"].count("]: ") == 5
        if n in ("21","64"):
            assert b[n]["entry"].count("]: ") == 4
        else:
            assert a[n] == b[n]


def main(out):
    trees = {"A": WORK/"lift", "B": WORK/"aggregate"}

    def pins():
        return {a: dict(**revision(t), tools={n: digest(t/"target/release"/n)
                for n in ("cairo-compile","sierra-compile")}) for a,t in trees.items()}

    data = dict(local=digest(Path(__file__)),sources=sources(),revisions=pins(),programs={})
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        src, si, ca = (Path(tmp)/("budget."+ext) for ext in ("cairo","sierra","casm"))
        for arm,t in trees.items():
            rows = data["programs"][arm] = {}
            for n,s in data["sources"].items():
                src.write_text(s)
                for tool,args in [("cairo-compile",["-s",src,si]),("sierra-compile",[si,ca])]:
                    subprocess.run([t/"target/release"/tool,*args],cwd=t,env=ENV,check=True,timeout=60)
                entry = next(line for line in si.read_text().splitlines() if "@F0(" in line)
                rows[n] = dict(casm=ca.read_text().splitlines(), entry=entry)
                print(arm,n,rows[n]["entry"],len(rows[n]["casm"]))
    assert pins() == data["revisions"]
    review(data)
    with out.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    main(Path(sys.argv[1]))
