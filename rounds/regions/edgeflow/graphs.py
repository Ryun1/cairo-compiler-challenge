"""Count the logical EqualityState copies in the two explicit forwarding phases."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"forwarding"))
import measure_projection as paired

HEADER=re.compile(r"^.*?TRACE .*?strategy.rs:\d+: \(([^\n]*)\)\n([^\n]+)\n",re.M)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def graph(text):
    # Work only from blk0. A syntactically present dead block contributes nothing.
    parts=re.split(r"^blk([0-9]+)(?: \(root\))?:\n",text,flags=re.M)
    edges={}
    for i,body in zip(parts[1::2],parts[2::2],strict=True):
        _,terminator=body.split("\nEnd:\n")
        term=terminator.strip()
        if term.startswith("Goto("):
            targets=[int(re.match(r"Goto\(blk(\d+)",term)[1])]
        elif term.startswith("Match("):
            targets=list(map(int,re.findall(r"=> blk(\d+),",term)))
        else:
            assert term.startswith(("Return(","Panic(")),term[:100]
            targets=[]
        assert int(i) not in edges
        edges[int(i)]=targets
    reached=set()
    todo=[0]
    while todo:
        v=todo.pop()
        if v not in reached:
            reached.add(v)
            todo.extend(edges[v])
    hist={}
    for v in reached:
        arity=str(len(edges[v]))
        hist[arity]=hist.get(arity,0)+1
    return hist


def collect(dump):
    headers=list(HEADER.finditer(dump))
    rows=[]
    previous={}
    for i,header in enumerate(headers):
        function,stage=header.groups()
        if not function.startswith("input::input::"):
            continue
        end=headers[i+1].start() if i+1<len(headers) else len(dump)
        body=dump[header.end():end].strip()
        if stage=="After VariableForwarding:":
            phase,original=previous[function]
            assert phase=="After ReorderStatements:"
            rows.append(dict(function=function,inputs=sha(original),result=sha(body),
                             fanout=graph(original)))
        previous[function]=(stage,body)
    assert rows
    return rows


def run(trees):
    results={}
    with tempfile.TemporaryDirectory(dir=paired.WORK) as tmp:
        src=Path(tmp)/"input.cairo"
        sierra=Path(tmp)/"out.sierra"
        for key,text in paired.sources().items():
            src.write_text(text)
            for arm,tree in trees.items():
                cmd=[tree/"target/release/cairo-compile","-s",src,sierra]
                out=subprocess.check_output(cmd,cwd=tree,text=True,stderr=subprocess.STDOUT,
                    timeout=240,env=dict(paired.ENV,RUST_LOG="optimization_dump=trace"))
                row=dict(source=paired.digest(src),sierra=paired.digest(sierra),phases=collect(out))
                del out
                if arm=="A":
                    results[key]=row
                else:
                    assert results[key]==row
    return results


def counts(row):
    histogram={}
    for p in row["phases"]:
        for k,n in p["fanout"].items():
            histogram[int(k)]=histogram.get(int(k),0)+n
    previous=sum(k*n for k,n in histogram.items())
    owned=sum(max(0,k-1)*n for k,n in histogram.items())
    assert previous-owned==sum(n for k,n in histogram.items() if k>0)
    return previous,owned,histogram


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    data=run({"A":paired.WORK/"projection","B":paired.WORK/"edgeflow"})
    for key,row in data.items():
        print(key,counts(row))
    with Path(sys.argv[1]).open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")
