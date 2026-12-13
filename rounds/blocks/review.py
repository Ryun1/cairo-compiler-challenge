"""Audit emitted words and both executions of every width on each source."""
import json
from collections import Counter
import trials
import verify

HERE=trials.HERE


def main():
    if not __debug__:
        raise ValueError("Enable assertions")
    verify.main()
    def read(key):
        row=trials.review(json.loads((HERE/f"{key}.json").read_text()))
        assert row["key"]==("0" if key=="control" else str(key))
        assert row["control"]==(key=="control")
        return row
    control=read("control")
    assert control["revision"]["commit"]=="9811ed653fac3a98ef816c6b08707f728ed977ab"
    assert read(0)["observations"]["1"]==control["observations"]["1"]
    totals={w:Counter() for w in (8,16)}
    for k in [*range(10),"app","core"]:
        d=read(k)
        assert d["revision"]==control["revision"] and d["machine"]==control["machine"]
        obs=d["observations"]
        base=obs["1"]["vm"]
        if k==0:
            for n in (1,8,9,16,17,96,97,256,257):
                name=f"cases::cases::sum_walk_{n}"
                print(n,*[[m[name][q] for q in ("steps","holes","gas","builtin.range_check_builtin")]
                           for m in (obs[str(w)]["vm"] for w in (1,8,16))])
        for w in totals:
            row=obs[str(w)]["vm"]
            changes=list(trials.diff(base,row))
            stats=Counter((label,"higher" if y>x else "lower") for _,label,x,y in changes)
            if k in ("app","core"):
                print(k,w,stats)
            else:
                totals[w].update(stats)
                assert max(y-x for _,f,x,y in changes if f=="steps")<=13
    print("columns by width", 1, 8, 16)
    print(totals)


if __name__=="__main__":
    main()
