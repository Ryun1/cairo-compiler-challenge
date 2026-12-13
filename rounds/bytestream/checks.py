"""Common release checks for the separate compiler and library experiments."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/"flow"))
import measure
import core
sys.path.insert(0,str(ROOT.parent/"language"))
import examples

BASE="c06331688d5c1b677c9b4969c330dbb34461ab03"


def load(home,name):
    return json.loads((home/f"{name}.json").read_text())


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def stats(label,changes):
    frequencies={}
    for field in sorted({k for n,k,x,y in changes}):
        d=[y-x for n,k,x,y in changes if k==field]
        frequencies[field]=(sum(x<0 for x in d),sum(x>0 for x in d))
    print(label,frequencies)
    return frequencies


def paired(home,src,prefix="",contract=False):
    control,one,two=[load(home,prefix+n) for n in ("control","one","two")]
    assert one==two
    assert not measure.verify(control)
    assert control["source"]==one["source"]==sha(src)
    assert control["revisions"]=={k:one["revisions"]["A"] for k in "AB"}
    assert control["samples"][0]==one["samples"][0]
    assert len(one["samples"][0]["vm"])==src.count("#[test]")
    if contract:
        assert one["classes"]["A"]==control["classes"]["A"]==control["classes"]["B"]
    return one,measure.verify(one)


def broad(home,pins,commit):
    assert [pins[k]["commit"] for k in "AB"]==[BASE,commit]
    lang=load(home,"language")
    assert lang["revisions"]==pins
    assert lang["source"]==sha(examples.source()) and lang["application"]
    baseline=lang["samples"][0]["vm"]
    assert len(baseline)==146 and sum(k.startswith("cairo_level_tests::") for k in baseline)==87
    assert baseline==load(ROOT.parent/"spectrum","language-one")["samples"][1]["vm"]
    suite=load(home,"core")
    assert suite["revisions"]==pins
    assert suite["abba"][0]==load(ROOT.parent/"spectrum","core")["abba"][1]
    pilot=load(home,"pilots")
    assert pilot["source"]==measure.digest(ROOT/"pilot.cairo")
    assert pilot["arms"]["before"]["words"]==713
    return measure.verify(lang),core.review(suite)


def artifacts(home,pins,programs,compile_all,rebuild):
    sizes=load(home,"sizes")
    if rebuild:
        assert sizes==compile_all()
    for i,key in enumerate(("before","after")):
        row=sizes[key]
        assert row["pin"]=={k:v for k,v in pins["AB"[i]].items() if k!="binary"}
        for name,counts in programs.items():
            assert row[name]["words"]==counts[i]
            assert row[name]["source"]==measure.digest(home/(name+".cairo"))
            for ext in ("sierra","casm"):
                assert row[name][ext]==measure.digest(home/f"{name}_{key}.{ext}")
    return sizes


def lean(file,count):
    out=subprocess.check_output(["lean","-DwarningAsError=true",file],text=True,timeout=180)
    print(out)
    assert out.count("axioms")==count and "sorryAx" not in out and "native" not in out
