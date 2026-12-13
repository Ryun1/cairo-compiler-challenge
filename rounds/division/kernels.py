"""Construct two straight-line CASM sequences for each observed arithmetic chain."""
from collections import Counter
from copy import deepcopy
import argparse
from pathlib import Path
import sys
import hashlib
import json
import random
import subprocess
import tempfile

from check_division import HERE, SOURCES, bounds, chains, hint

W = 1<<128
LOAD, RET = 0x480680017fff8000, 0x208b7fff7fff7ffe


def word(flags, dst, a, b):
    out = flags
    for off in (b,a,dst):
        if not -32768 <= off < 32768:
            raise ValueError(off)
        out = (out<<16) + off+32768
    return out


def sequence(group, fuse):
    words = [LOAD,0]
    hints = []
    rc = 0
    left = -1
    blocks = []
    for i,row in enumerate(group):
        d = int(row["cells"][2])
        end = i+1 == len(group)
        feed_q = not end and group[i+1]["cells"][1]==row["cells"][4]
        shared = fuse and not end
        start = len(words)
        h = deepcopy(row["hints"][0][1][0])
        h["DivMod"]["lhs"]["Deref"] = dict(register="AP",offset=left)
        hints.append([start,[h]])
        before = rc
        ap = 0

        def check(cell):
            nonlocal ap,rc
            # [ap + cell - ap_change] = [[fp - 3] + rc], ap++
            words.append(word(0x4802,cell-ap,-3,rc))
            ap += 1
            rc += 1

        if not shared or feed_q:
            check(1)
        words.extend([word(0x4824,2-ap,1-ap,1),W-d])
        ap += 1
        check(2)
        if not shared or not feed_q:
            check(0)
        assert ap == (3 if shared else 4)
        # Materialize the product in cell 3 and keep AP at 4 in both cases.
        words.extend([word(0x4844 if shared else 0x4044,3-ap,-ap,1),d])
        words.append(word(0x4030,left-4,-1,-3))
        blocks.append((start,before,left,d,feed_q,shared,words[start:]))
        left = -4 if feed_q else -3
    words.append(RET)
    return dict(words=list(map(str,words)),hints=hints),blocks


def vectors(group):
    low,high = bounds(group[0]["types"][0])
    values = {low,high,low+1,high-1,0,1,2}
    scale = 1
    for r in group:
        d = int(r["cells"][2])
        scale *= d
        for k in (d, scale, high//d*d):
            values.update([k-1,k,k+1])
    rng = random.Random(group[0]["i"])
    values = sorted(x for x in values if low<=x<=high)
    values += [rng.randrange(low,high+1) for _ in range(32-len(values))]
    for x in values:
        cells = [x]
        for i,row in enumerate(group):
            lo,hi = bounds(row["types"][0])
            assert lo <= x <= hi
            d = int(row["cells"][2])
            q,r = divmod(x,d)
            cells.extend([q,r,r+W-d,q*d])
            if i+1<len(group):
                x = q if group[i+1]["cells"][1]==row["cells"][4] else r
        yield list(map(str,cells))


def groups():
    reports = json.loads((HERE/"receipt.json").read_text())["reports"]
    return [(name,g) for name in ("sha256","blake2s")
            for g in chains(reports[name]["rows"]) if len(g)>1]


def inputs(fuse):
    cases = []
    for _,group in groups():
        data,_ = sequence(group,fuse)
        cases.append(dict(**data,samples=list(vectors(group))))
    return json.dumps(cases,sort_keys=True,separators=(",",":")).encode()


def verify(programs):
    """Decode the measured arithmetic, independently deriving offsets from the route."""
    lines = [(HERE/n).read_text() for n in (*SOURCES, "Kernels.lean")]
    lines.append("namespace Checked.DivMod")
    checks = Counter()
    for fuse, cases in programs.items():
        for (_, group), case in zip(groups(), json.loads(cases), strict=True):
            words = list(map(int, case["words"]))
            assert words[:2] == [LOAD, 0] and words[-1] == RET
            assert len(case["hints"]) == len(group)
            assert len(case["samples"]) == 32
            ds = [int(r["cells"][2]) for r in group]
            lines.append(f"example : safe {ds} = true := by decide +kernel")
            pc, rc, left = 2, 0, -1
            for i, d in enumerate(ds):
                final = i == len(ds)-1
                short = fuse and not final
                size = 7 if short else 8
                block = words[pc:pc+size]
                record = hint(case["hints"][i:i+1])
                lines.append(f"example : ({record} : Hint) = ⟨{pc},ap ({left}),{d},ap 0,ap 1⟩"
                             " := by decide +kernel")
                args = f"(ap ({left})) ⟨true,-3⟩ {rc} {d}"
                if not final:
                    route = group[i]["cells"][4:].index(group[i+1]["cells"][1])
                    feed = ("true", "false")[route]
                if short:
                    lines.append(f"example : parseShort {feed} {block} = "
                                 f"some (shortTemplate {feed} {args}) := by decide +kernel")
                    checks["short_"+feed] += 1
                else:
                    lines.append(f"example : parse {block} = some (template {args})"
                                 " := by decide +kernel")
                    checks["standard"] += 1
                if not final:
                    left = -4 + route
                pc += size
                rc += 2 if short else 3
            assert pc == len(words)-1
    assert checks == dict(standard=191, short_true=18, short_false=67)
    lines.append("end Checked.DivMod")
    content = "\n".join(lines)+"\n"
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"Kernels.lean"
        path.write_text(content)
        run = subprocess.run(["lean", "-j2", "-M", "2800", "-DwarningAsError=true", path],
                             text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
        if run.returncode or "sorryAx" in run.stdout or "_native" in run.stdout:
            raise ValueError(run.stdout[:3600])
        for name in ("short_ok", "last_ok", "equivalent", "interpret"):
            assert f"DivMod.{name}' depends on axioms" in run.stdout
    return dict(blocks=checks, source=hashlib.sha256(content.encode()).hexdigest())


def execute(binary, programs, fuse):
    run = subprocess.run([binary], input=programs[fuse], capture_output=True, timeout=60)
    if run.returncode:
        raise ValueError(run.stderr[:800])
    totals = Counter()
    for (_, group), row in zip(groups(), json.loads(run.stdout), strict=True):
        n = len(group)
        saved = n-1 if fuse else 0
        assert row == dict(steps=6*n+2-saved, holes=0, words=8*n+3-saved,
                           builtins={"range_check": 3*n-saved})
        totals.update(steps=row["steps"], words=row["words"], holes=row["holes"],
                      range_check=row["builtins"]["range_check"])
    return dict(fused=fuse, per_sweep=totals, digest=hashlib.sha256(run.stdout).hexdigest())


def experiment():
    from review import TREE, ENV, WORK, host, digest, revision
    pinned = json.loads((HERE/"receipt.json").read_text())
    assert revision(TREE) == pinned["compiler"]
    sources = {n:digest(HERE/n) for n in ("receipt.json","Kernels.lean","kernels.py","runner.rs",
                                        "check_division.py","../flow/link.py",*SOURCES)}
    programs = {f:inputs(f) for f in (False, True)}
    proof = verify(programs)
    baseline, candidate = map(json.loads, programs.values())
    assert [b["samples"] for b in baseline] == [c["samples"] for c in candidate]
    assert Counter(len(g) for _,g in groups()) == {2:21, 3:32}
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        runner = Path(tmp)/"runner"
        subprocess.run([sys.executable, HERE.parent/"flow/link.py", TREE, runner, HERE/"runner.rs"],
                       check=True, env=ENV)
        control = [execute(runner, programs, False) for _ in range(4)]
        trials = [[execute(runner, programs, f) for f in (False, True, True, False)]
                  for _ in range(2)]
    a, b = trials[0][:2]
    assert control == [a]*4 and trials == [[a,b,b,a]]*2
    assert all(digest(HERE/n) == h for n,h in sources.items())
    return dict(compiler=pinned["compiler"], local=sources, machine=host(), proof=proof,
                programs=[hashlib.sha256(p).hexdigest() for p in programs.values()],
                sweeps=32, groups=len(baseline), control=control, trials=trials)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path)
    args = parser.parse_args()
    data = experiment()
    if args.capture:
        with args.capture.open("x") as f:
            json.dump(data, f, indent=2, sort_keys=True)
            f.write("\n")
    else:
        stored = json.loads((HERE/"experiment.json").read_text())
        assert {**data, "machine": stored["machine"]} == stored
    print(data["proof"], data["trials"][0][:2])
