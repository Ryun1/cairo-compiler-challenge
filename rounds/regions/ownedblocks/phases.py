"""Paired traffic and formatted input and output for real compilation stages."""
from pathlib import Path
import hashlib
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"contracts"))
import measure_size as projects
from measure_size import APP, cycle, link, read, save, staking_setup
import volume

STAGES = ("PreOptimizations", "PostBaseline", "Final")


def client(phase):
    if phase not in ("reorganize", "movement"):
        raise ValueError("Unknown phase")
    text=(HERE.parent/"contracts/client.rs").read_text()
    src=(HERE/"phases.rs").read_text()
    src=src.replace("#[cfg("+phase+")]", "")
    other="movement" if phase=="reorganize" else "reorganize"
    # Keep one direct call in the meter.
    a=src.index("#[cfg("+other+")]")
    b=src.index(";",a)
    src=src[:a]+src[b+1:]
    text=text.replace("    compiled.sierra_program.program\n",
                      "    audit(&compiler.db, &compiled.sierra_program.program);\n"
                      "    compiled.sierra_program.program\n")
    text=text.replace("    compile_prepared_db_program(\n",
                      "    let program = compile_prepared_db_program(\n")
    text=text.replace("    .unwrap()\n}\n\nfn main()",
                      "    .unwrap();\n    audit(&db, &program);\n    program\n}\n\nfn main()")
    assert text.count("audit(&")==2
    allocator=(HERE.parent/"relationindex/traffic.rs").read_text()
    return text + "\n" + src.replace("//!", "//") + "\n" + \
        allocator[allocator.index("struct Meter;"):allocator.index("fn run(")]


def metadata(phase):
    return dict(script=cycle.digest(Path(__file__)), phase=phase,
                driver=hashlib.sha256(client(phase).encode()).hexdigest())


def execute(tmp, tree, arm, case):
    root = APP if case=="app" else staking_setup.ROOT
    with tempfile.TemporaryDirectory(dir=tmp) as directory:
        out=Path(directory)
        proc=subprocess.run([tmp/arm, case, root, out], cwd=tree, env=cycle.ENV,
                            capture_output=True, text=True, timeout=600)
        if proc.returncode:
            raise ValueError((arm,case,proc.stderr[-1200:]))
        rows={}
        for stage,line in zip(STAGES,proc.stdout.splitlines(),strict=True):
            name,*values=line.split()
            assert stage==name
            bodies,statements,old,new,calls,requested=map(int,values)
            rows[name]=dict(bodies=bodies, statements=statements, old=old, new=new,
                            calls=calls, requested=requested, input=cycle.digest(out/(name+"-in")),
                            output=cycle.digest(out/(name+"-out")))
        return dict(arm=arm, stages=rows, sierra=cycle.digest(out/"original.sierra"),
                    canonical=cycle.digest(out/"program.sierra"))


def run(path, phase):
    trees=projects.TREES
    data=dict(**metadata(phase), machine=cycle.host(), revisions=projects.pin_cli(),
              libs={}, binaries={}, project=staking_setup.verify(), samples={})
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as folder:
        tmp=Path(folder)
        driver=tmp/"driver.rs"
        driver.write_text(client(phase))
        for arm,t in trees.items():
            data["libs"][arm]=link(t,tmp/arm,driver=driver)
            data["binaries"][arm]=cycle.digest(tmp/arm)
        for case in ("app","stake"):
            rows=[]
            for arm in "ABBA":
                row=execute(tmp,trees[arm],arm,case)
                rows.append(row)
                print(case,arm,[r["calls"] for r in row["stages"].values()],flush=True)
            data["samples"][case]=rows
        assert data["revisions"]==projects.pin_cli() and data["project"]==staking_setup.verify()
        assert data["binaries"]=={k:cycle.digest(tmp/k) for k in trees}
    save(path,data)


def verify(path, phase):
    data=read(path)
    ref=read(path.with_name("projects.json"))
    assert all(data[k]==v for k,v in metadata(phase).items())
    for key in ("libs","revisions","project","machine"):
        assert data[key]==ref[key]
    for case in ("app","stake"):
        rows=data["samples"][case]
        first=ref["samples"][case][0]
        assert "".join(r["arm"] for r in rows)=="ABBA"
        assert all(r[k]==first[k] for r in rows for k in ("sierra","canonical"))
        for name in STAGES:
            stats=[dict(arm=r["arm"], **r["stages"][name]) for r in rows]
            keys=("input","output","bodies","statements","old","new")
            assert len({tuple(r[k] for k in keys) for r in stats})==1
            assert all(min(r["calls"],r["requested"],r["bodies"],r["old"],r["new"])>0
                       and r["bodies"]<=first["functions"] for r in stats)
            print("|",case,name,"|",stats[0]["bodies"],"|",stats[0]["statements"],
                  "|"," | ".join(volume.reduction(stats,lambda r:r[k])
                                 for k in ("calls","requested")),"|")
