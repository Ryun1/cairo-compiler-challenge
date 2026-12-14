"""Bind the shipped class and the entry's call graph to kernel-checked division slots."""
from bisect import bisect_right
from collections import defaultdict
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/"commission"),str(HERE.parents[1]/"divisioncheck")]
from link_driver import cycle,link
from capture_class import digest,pack
from dynamic_window import P,from_row
from verify_dynamic import certify,constant_term,LIBRARY,reject

EXPORT=HERE/"../../divisioncheck/export.rs"


def sources():
    names=["linerates/windows.py","contracts/link.py","../divisioncheck/export.rs",
           "../divisioncheck/dynamic_window.py","../divisioncheck/verify_dynamic.py",
           "../divisioncheck/capture_class.py","../ratiocheck/Slots.lean","../ratiocheck/Kernel.lean",
           "commission/Ratio.lean",*("../"+k for k in LIBRARY)]
    names.extend("../divisioncheck/"+k+".lean" for k in ("Facts","Decode","Typed"))
    return {name:cycle.digest(HERE.parent/name) for name in names}


def driver(crate,contract,entry):
    text=EXPORT.read_text()
    for old,new in (("staking::staking::staking::Staking",contract),('"staking"',f'"{crate}"'),
                    ("get_stakers",entry)):
        assert old in text
        text=text.replace(old,new)
    return text


def capture(tree,project,crate,contract,entry,path):
    def pins():
        return dict(version=cycle.revision(tree),sources=sources(),machine=cycle.host(),
                    bench=cycle.digest(tree/"tests/benches/common/mod.rs"),
                    params=[crate,contract,entry])
    meta=pins()
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as tmp:
        source=Path(tmp)/"site.rs"
        source.write_text(driver(crate,contract,entry))
        exe=Path(tmp)/"site"
        libs=link(tree,exe,driver=source,extra=("cairo_lang_casm","cairo_lang_runner"))
        executable=cycle.digest(exe)
        def collect():
            return json.loads(subprocess.check_output([exe,project],cwd=tree,env=cycle.ENV,
                                                       timeout=480))
        result=collect()
        print(result["name"],result["hash"],len(result["rows"]),flush=True)
        assert result==collect() and pins()==meta and executable==cycle.digest(exe)
    record=dict(**meta,driver=executable,libs=libs,result=result,repeats=[digest(result)]*2)
    with path.open("xb") as out:
        out.write(gzip.compress(pack(record),mtime=0))


def read(path,versions,machine,tools,params,hashed,size):
    record=json.loads(gzip.decompress(path.read_bytes()))
    assert record["params"]==list(params)
    assert record["machine"]==machine and record["sources"]==sources()
    assert record["version"].items()<=versions["B"].items()
    assert tools["classes"]["libs"].items()<=record["libs"].items()
    artifact=record["result"]
    assert record["repeats"]==[digest(artifact)]*2
    assert artifact["name"]==params[1] and artifact["hash"]==hashed
    assert len(artifact["class"]["bytecode"])==size
    return artifact


def reachable(data,words):
    code=data["class"]
    table=data["functions"]
    sizes=code["bytecode_segment_lengths"]
    stmts=[]
    start=0
    for i,((index,s,pc),count) in enumerate(zip(table,sizes,strict=True)):
        assert i==index and pc==start and count>0
        start+=count
        stmts.append(s)
    assert start==len(words) and sorted(set(stmts))==stmts
    root=data["entry"]
    [entry]=[x for x in code["entry_points_by_type"]["EXTERNAL"] if x["selector"]==data["selector"]]
    assert entry["offset"]==table[root][2]
    def owner(stmt,pc,end):
        i=bisect_right(stmts,stmt)-1
        assert 0<=i and table[i][2]<=pc<end<=table[i][2]+sizes[i]
        return i
    edges=defaultdict(set)
    stop=0
    for stmt,pc,end,callee in data["calls"]:
        assert 0<=callee<len(table) and stop<=pc and end==pc+2
        assert words[pc]==0x1104800180018000 and (pc+words[pc+1])%P==table[callee][2]
        edges[owner(stmt,pc,end)].add(callee)
        stop=end
    live=set()
    pending={root}
    while pending:
        i=pending.pop()
        live.add(i)
        pending.update(edges[i]-live)
    return owner,live


def certificate(data):
    artifact=data["class"]
    words=[int(n,16) for n in artifact["bytecode"]]
    hints=artifact["hints"]
    assert int(artifact["prime"],16)==P and all(0<=n<P for n in words)
    pcs=[i for i,h in hints if h and 0<=i<len(words)]
    assert len(pcs)==len(hints) and pcs==sorted(set(pcs))
    owner,live=reachable(data,words)
    dynamic=[]
    fixed=[]
    sites=[]
    stop=0
    for row in data["rows"]:
        start=row["pc"]
        assert stop<=start
        stop=row["end"]
        f=owner(row["stmt"],start,stop)
        d=row["refs"][2]
        if d.isdecimal():
            fixed.append(constant_term(row,words,hints))
            kind="fixed"
        else:
            dynamic.append(from_row(row,words,hints))
            kind=str(dynamic[-1].k)
        sites.append(dict(function=f,reachable=f in live,pc=start,end=stop,kind=kind))
    rejected=reject(dynamic)
    count=sum(1 for w in dynamic for _ in w.mutations())
    print("Divisions",sites,"mutations",count,flush=True)
    assert dynamic and fixed and rejected
    theorem=certify(dynamic,rejected,constants=fixed)
    return dict(sites=sites,reachable=sorted(live),mutations=count,kernel_rejected=len(rejected),
                proof=theorem,sources=sources())
