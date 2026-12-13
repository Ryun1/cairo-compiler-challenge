"""Validate source attribution and existing snapshot inventory before updating."""
import json
from pathlib import Path
import shutil
import sys
import fixtures

art=fixtures.art
HERE=fixtures.HERE


def verify():
    if not __debug__:
        raise ValueError("Enable assertions")
    d=json.loads((HERE/"fixtures.json").read_text())
    assert d["source"]==fixtures.digest(art.HERE/"artifacts.rs")
    s=d["stages"]
    assert set(s)==set(fixtures.STAGES)
    assert [s[t]["commit"][:9] for t in fixtures.STAGES]==[
        "7778a7e5c","e30c07e3c","dfe79e040","8f11aed72","31eece534"]
    before=s["selection"]["rows"]
    after=s["ledger"]["rows"]
    assert before==s["u256regions"]["rows"]
    assert after==s["elisionrun/balances"]["rows"]==s["elisionrun/tails"]["rows"]
    assert before.keys()==after.keys() and len(after)==20
    assert not any(r["changed"] for r in before.values())
    assert sum(bool(r["changed"]) for r in after.values())==8
    for n,b in after.items():
        a=before[n]
        if not b["changed"]:
            assert a==b
            continue
        assert b["words"]<a["words"] and b["sierra"]<a["sierra"]
        assert a["hints"]==b["hints"] and not b["lost"] and not b["gained"]
        assert a["hash"]!=b["hash"]
        print(n,a["words"],b["words"])
    return after


def install(source,target):
    changes=[]
    for name,b in verify().items():
        stem=name.replace("::","__")
        for ext in b["changed"]:
            src=source/(stem+ext)
            dest=target/art.FIXTURES/(stem+ext)
            assert fixtures.digest(src)==b["compiled"][ext]
            assert fixtures.digest(dest)==b["stored"][ext]
            changes.append((src,dest))
    assert len(changes)==22
    for src,dest in changes:
        shutil.copyfile(src,dest)


if __name__=="__main__":
    if len(sys.argv)==1:
        verify()
    else:
        install(Path(sys.argv[1]),Path(sys.argv[2]))
