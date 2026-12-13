"""Retain first panic labels, recover both arms, separate successes from failures."""
from collections import Counter
import json
import sys
from measure_mixed import HERE, graphs, run


def review(partial=False):
    if not __debug__:
        raise ValueError("Use assertions")
    d=HERE/"check"
    control=HERE/"control"
    meta=json.loads((d/"manifest.json").read_text())
    ref=json.loads((control/"manifest.json").read_text())
    assert meta["machine"]==ref["machine"]
    assert meta["generator"]==ref["generator"]==run.digest(HERE/"graphs.py")
    assert ref["revisions"]["A"]==ref["revisions"]["B"]==meta["revisions"]["A"]
    assert meta["revisions"]["A"]["commit"]=="f8bc09b8fd32a6452fe9d41485df1f833f7223a9"
    assert meta["revisions"]["B"]["commit"]=="31eece53498ceca9814ea5f98a375a0867cd923b"
    assert meta["seeds"]==list(range(73100,73356))
    a=run.review(control/"73100.json",73100)
    assert a["baseline"]==run.review(d/"73100.json",73100)["baseline"]
    assert not a["changes"]
    entries=Counter()
    deltas=Counter()
    worst={}
    for seed in meta["seeds"]:
        path=d/f"{seed}.json"
        if partial and not path.exists():
            break
        row=run.review(path,seed)
        code=graphs.source(seed).split("\n\n")
        assert len(code)==64
        def label(i):
            return ("sum","debit","mixed","signed","widen","price","stop","skip")[i%8],(
                "panic" if "#[should_panic" in code[i] else "ok")
        entries.update(label(i) for i in range(64))
        for name,field,x,y in row["changes"]:
            g,k=label(int(name.split("_")[-1]))
            deltas[g,k,field,"up" if y>x else "down"]+=1
            if y>x:
                worst[k,field]=max(worst.get((k,field),(0,)),(y-x,seed,name,x,y))
    print("cases",sum(entries.values()),"panic",sum(v for (g,k),v in entries.items() if k=="panic"))
    for key in ("steps","gas","holes","builtin.range_check_builtin"):
        print(key,Counter({(k,t):sum(v for (g,l,f,d),v in deltas.items() if l==k and d==t and f==key)
                           for k in ("ok","panic") for t in ("up","down")}))
    print("largest",worst)
    for g,k in sorted(entries):
        print(g,k,entries[g,k],*[deltas[g,k,f,d] for f in ("steps","gas") for d in ("up","down")])


if __name__=="__main__":
    review("--partial" in sys.argv)
