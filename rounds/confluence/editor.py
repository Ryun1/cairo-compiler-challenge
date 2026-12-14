"""Verify edit and diagnostic streams even if the compiler changes class code."""
from pathlib import Path
import json
import sys
from statistics import median

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"recompile"))
import diagnostics
from diagnostics import cycle,edits

ARMS={"A":"certified","B":"confluence"}
PINS=["af2058f56c179ff71c60c061ea736c0134499f9f","c3f906e732490ca24d428932a6f84f23cef27417"]
SEEDS=[0,*range(601,637,3)]


def sources():
    return [cycle.digest(Path(f)) for f in (__file__,edits.__file__,cycle.__file__,
                 cycle.HERE/"client.rs",diagnostics.__file__,diagnostics.DRIVER)]


def save(file,data):
    with file.open("x") as fp:
        json.dump(data,fp,sort_keys=True,separators=(",",":"))
        fp.write("\n")


def capture(root):
    root.mkdir(exist_ok=False)
    # Keep the linked clients in the scratch directory, independent of
    # the published hashes. Every state has two separate fresh references.
    folder=cycle.WORK/"confluencerun"/"editor"
    folder.mkdir(exist_ok=False)
    cycle.FOLDER=folder
    libs={k:edits.link(cycle.WORK/t,folder/t) for k,t in ARMS.items()}
    meta=dict(source=sources(),deps=libs,machine=cycle.host(),pins=cycle.pins(ARMS))
    save(root/"links.json",meta)
    for index,seed in enumerate(SEEDS):
        names=ARMS if seed else dict(A=ARMS["A"],B=ARMS["A"])
        order="ABBA" if index%2==0 or seed==0 else "BAAB"
        row=dict(pins=cycle.pins(names),order=order,seed=seed,steps=12,mode="cycle",
                 machine=cycle.host(),source=cycle.digest(cycle.HERE/"client.rs"))
        row["fresh"]={k:cycle.exercise(t,"fresh",12,seed) for k,t in names.items()}
        row["samples"]=[cycle.exercise(names[k],"cycle",12,seed) for k in order]
        validate(row)
        assert meta["pins"]==cycle.pins(ARMS)
        save(root/f"cycle{seed}.json",row)
        print("cycle",seed,flush=True)
    diagnostics.ARMS=ARMS
    save(root/"errors.json",diagnostics.build())


def validate(row):
    for k in "AB":
        matches=[s for a,s in zip(row["order"],row["samples"]) if a==k]
        # Apply the same per-arm output and edit invariants without
        # imposing cross-compiler identity on optimized bytecode.
        assert len(matches)==2
        cycle.validate(dict(row,fresh=row["fresh"][k],samples=[*matches,*matches]))
    return [tuple(r[4] for r in row["fresh"][k]["values"]) for k in "AB"]


def review(root):
    meta=edits.read(root/"links.json")
    assert meta["source"]==sources()
    for k,n,pin in zip("AB",ARMS.values(),PINS):
        image=edits.read(HERE.parent/n/"link.json")
        assert image["machine"]==meta["machine"]
        assert meta["pins"][k]["commit"]==pin
        compiler=image["compiler"]
        assert all(v==compiler[f] for f,v in meta["pins"][k].items() if f!="binary")
        assert all(v==meta["deps"][k][lib] for lib,v in compiler["libs"].items())
    rows=[]
    changed=0
    for index,seed in enumerate(SEEDS):
        row=edits.read(root/f"cycle{seed}.json")
        assert row["seed"]==seed and row["steps"]==12 and row["mode"]=="cycle"
        assert row["machine"]==meta["machine"] and row["order"]==("BAAB" if index%2 and seed else "ABBA")
        pins=meta["pins"]
        assert row["pins"]==(pins if seed else dict(A=pins["A"],B=pins["A"]))
        a,b=validate(row)
        if not seed:
            assert a==b
        else:
            changed+=sum(x!=y for x,y in zip(a,b))
        rows.append(row)
    print("distinct fresh outputs across versions",changed,"of",12*(len(rows)-1))
    def show(key,metric):
        pairs=[[median(metric(s) for k,s in zip(row["order"],row["samples"]) if k==a)
                for a in "AB"] for row in rows]
        print(key,"same-code",*(round(x,3) for x in pairs[0]))
        print(key,"paired",*(round(median(v),3) for v in zip(*pairs[1:])),
              "wins",sum(x>y for x,y in pairs[1:]),"of",len(pairs)-1)
    show("warm ms",lambda s:median(v[2] for v in s["values"][1:])/1e6)
    show("cold ms",lambda s:s["values"][0][2]/1e6)
    show("RSS MB",lambda s:s["rss"]/1e6)
    err=edits.read(root/"errors.json")
    old=edits.read(HERE.parent/"recompile/diagnostics.json")
    assert err["machine"]==meta["machine"] and err["source"]==old["source"]==diagnostics.hashes()
    assert err["deps"]==meta["deps"]
    assert [row[:2] for row in err["observations"]]==[row[:2] for row in old["observations"]]
    for k in "AB":
        assert all(err["pins"][k][n]==v for n,v in meta["pins"][k].items() if n!="binary")
        values=[s for a,_,s in err["observations"] if a==k]
        assert len(values)==2 and values[0]==values[1] and len(values[0])==120
        assert [(n,d,bool(h)) for n,d,h in values[0]]==[(n,d,bool(h)) for n,d,h in old["observations"][0][2]]
        assert sum(not h for _,_,h in values[0])==78
        assert len(set(h for _,_,h in values[0] if h))==7


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    target=HERE/"editor"
    if len(sys.argv)>1:
        target=Path(sys.argv[1])
        capture(target)
    review(target)
