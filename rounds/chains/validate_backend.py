"""Compare emitted division sites with the certified baseline, checking both short routes."""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"division"))
from check_division import SOURCES, chains, extract, term
sys.path.insert(0, str(HERE.parent/"flow"))
import classes
from measure import WORK, ENV, revision, digest

PROOFS = tuple("../division/"+p for p in (*SOURCES, "Kernels.lean")) + ("Backend.lean",)
FILES = (*PROOFS, "validate_backend.py", "consumer.patch", "classes.json",
         "../division/check_division.py", "../division/receipt.json", "../division/extract.rs",
         "../validation/compile.rs", "../validation/validate.py", "../validation/receipt.json")


def load(path):
    return json.loads((HERE/path).read_text())


def capture():
    pinned = load("../validation/receipt.json")
    tree = WORK/"divapps"
    rev = revision(tree)
    assert rev["tree"] == load("classes.json")["revisions"]["B"]["tree"]
    reports = {}
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        assert classes.prepare(WORK.parents[1]/"starknet-zig", root) == load("classes.json")["inputs"]
        for tool, source in (("compile","../validation/compile.rs"), ("extract","../division/extract.rs")):
            subprocess.run([sys.executable,HERE.parent/"flow/link.py",tree,root/tool,HERE/source],
                           env=ENV,check=True)
        for case in (*classes.CASES,*reversed(classes.CASES)):
            path = root/(case+".json")
            with path.open("wb") as f:
                subprocess.run([root/"compile",case,root/case],cwd=tree,env=ENV,stdout=f,
                               check=True,timeout=180)
            original = json.dumps(json.loads(path.read_text()),sort_keys=True).encode()
            assert hashlib.sha256(original).hexdigest() == pinned["classes"][case]
            report = extract(root/"extract",path)
            assert reports.setdefault(case,report) == report
            print(case,len(report["rows"]),flush=True)
    assert revision(tree) == rev
    return reports


def check(reports):
    base = load("../division/receipt.json")["reports"]
    a,b,c,d = load("classes.json")["samples"]
    assert a == d and b == c
    assert set(reports) == set(base) == set(classes.CASES)
    lines = [(HERE/f).read_text() for f in PROOFS]
    lines += ["namespace Checked.DivMod", "set_option maxRecDepth 4096"]
    counts = Counter()
    examples = {}
    for case in classes.CASES:
        orig, new = base[case], reports[case]
        before, after = a["classes"][case],b["classes"][case]
        assert before["compiled_hash"] == orig["hash"] and after["compiled_hash"] == new["hash"]
        assert all(before[k] == after[k] for k in ("abi","sierra","selectors","unsupported"))
        delta = 0
        for old, group in zip(chains(orig["rows"]),chains(new["rows"]),strict=True):
            assert len(old)==len(group)
            sites = [f"s_{case}_{row['i']}" for row in group]
            for name, row in zip(sites,group,strict=True):
                lines.append(f"def {name} : Site := {term(row)}")
            for i,(x,y,name) in enumerate(zip(old,group,sites,strict=True)):
                assert all(x[k] == y[k] for k in ("types","i","ap","straight"))
                assert x["cells"][1:3] == y["cells"][1:3]
                assert x["cells"][4:] == y["cells"][4:]
                assert x["pc"] - y["pc"] == delta
                if i+1 == len(group):
                    lines.append(f"example : {name}.valid = true := by decide +kernel")
                    counts["standard"] += 1
                else:
                    feed = "true" if y["cells"][4] == group[i+1]["cells"][1] else "false"
                    lines.append(f"example : {name}.sharedValid {feed} = true := by decide +kernel")
                    lines.append(f"example : linked {name} {sites[i+1]} {feed} = true := by decide +kernel")
                    examples.setdefault(feed,y)
                    counts["quotient" if feed=="true" else "remainder"] += 1
                    delta += 1
            if len(group)>1:
                ds = ",".join(s+".info.d" for s in sites)
                lines.append(f"example : safe [{ds}] = true := by decide +kernel")
                lines.append(f"example : [{ds}].prod ≤ 2^122 := by decide +kernel")
        assert delta == before["bytecode"] - after["bytecode"]
        assert delta == {"sha256":45,"blake2s":40}.get(case,0)
        assert (before == after) == (delta == 0)
    assert counts == dict(standard=256,quotient=18,remainder=67)
    for feed,row in examples.items():
        other = "true" if feed == "false" else "false"
        lines.append(f"example : Site.sharedValid {term(row)} {other} = false := by decide +kernel")
        counts["negative"] += 1
        # Flip every bit of each of the five instruction words, and both constants.
        for j,w in enumerate(row["words"]):
            immediate = j in ((2,5) if feed=="true" else (1,5))
            for bit in range(1 if immediate else 64):
                bad = deepcopy(row)
                bad["words"][j] = str(int(w) ^ (1 << bit))
                lines.append(f"example : Site.sharedValid {term(bad)} {feed} = false := by decide +kernel")
                counts["negative"] += 1
    assert counts["negative"] == 646
    lines.append("end Checked.DivMod")
    content = "\n".join(lines)+"\n"
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"Check.lean"
        path.write_text(content)
        run = subprocess.run(["lean","-j2","-M","2800","-DwarningAsError=true",path],
                             text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=300)
        if run.returncode or "sorryAx" in run.stdout or "_native" in run.stdout:
            raise ValueError(run.stdout[:3600])
        for name in ("product_safe","shared_suffix","sound","last_ok","transport","equivalent"):
            assert f"DivMod.{name}' depends on axioms" in run.stdout
    return dict(counts=counts, proof=run.stdout, source=hashlib.sha256(content.encode()).hexdigest())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture",type=Path)
    parser.add_argument("--rebuild",action="store_true")
    args = parser.parse_args()
    local = {p:digest(HERE/p) for p in FILES}
    if args.capture:
        reports = capture()
        proof = check(reports)
        with args.capture.open("x") as f:
            json.dump(dict(local=local,reports=reports,proof=proof),f,sort_keys=True,separators=(",",":"))
            f.write("\n")
    else:
        data = load("receipt.json")
        assert local == data["local"]
        reports = data["reports"]
        if args.rebuild:
            assert capture() == reports
        proof = check(reports)
        assert proof == data["proof"]
    print(proof["counts"])
