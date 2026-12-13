"""Recheck every runtime u128_safe_divmod instance in the captured programs."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import collect
from check_site import check_program, source, require
from collect import BASE, TEST, HERE, TEMP, digest
import model
import wrapper

COMMITS = {"A":"fbf9cda8207660f167c57b81429b8d4ded5a5fe5",
           "B":"9e38028fa587e0ca27f17c281028d4b4e1998f3a"}
PRICING = {"A":COMMITS["B"], "B":"3f17988a10cc3da19947fae9a7d23fed0c9811a4"}
LIBRARY = ("../proof/Arithmetic.lean", "../proof/Product.lean", "../radix/Guarantee.lean",
           "../radix/Verifier.lean", "../validation/Translation.lean", "../division/Division.lean",
           "../translation/Functions.lean", "Runtime.lean", "Site.lean", "Caller.lean")


def validate(data, pricing):
    commits = PRICING if pricing else COMMITS
    require(data["cases"] == collect.CASES, "source mismatch")
    require(data["sources"] == {p:digest(HERE/p)
                                for p in ("collect.py","assemble.rs","../translation/capture.py")},
            "capture source mismatch")
    require(set(data["programs"]) == set(commits), "wrong compiler pair")
    for arm,commit in commits.items():
        require(data["revisions"][arm]["commit"] == commit, "wrong revision")
        require(set(data["programs"][arm]) == set(collect.CASES), "missing capture")
    expected = [collect.sample(arm,data["programs"][arm]) for arm in "ABBA"]
    require(data["samples"] == expected, "missing or changed sample")


def generate(data, pricing=False):
    validate(data,pricing)
    if pricing:
        original = json.loads((HERE/"receipt.json").read_text())
        validate(original,False)
        require(original["programs"]["B"] == data["programs"]["A"],
                "overlapping compiler produced different programs")
    lines = [(HERE/path).read_text() for path in LIBRARY]
    lines.extend(["namespace Checked.Runtime128", "open Translation DivMod Outputs",
                  "set_option maxHeartbeats 2000000"])
    counts = Counter()
    images, fragments = set(), set()
    for arm in ("A","B"):
        for name,record in sorted(data["programs"][arm].items()):
            sites = check_program(record)
            wide = not pricing and arm == "A" and name in ("rate","both")
            shared = pricing and arm == "B" and name in ("guard","both")
            expected = 0 if wide else 1 if shared or name in ("divide","rate") else 2
            require(len(sites) == expected, "wrong site inventory")
            require((" = u256_safe_divmod;" in record["sierra"]) == wide, "wrong width")
            if wide:
                counts["outside_fragment"] += 1
                continue
            wrapper.reassemble(name,record)
            wrapper.check(name,record)
            labels = []
            images.add(tuple(record["words"]))
            counts["images"] += 1
            for i,(site,words) in enumerate(sites):
                counts["sites"] += 1
                counts.update(model.exercise(site,words))
                fragments.add(tuple(words))
                label = f"{arm}_{name}_{i}"
                labels.append(label)
                obligations,n = source(label,site,words,label == "A_divide_0")
                lines.extend(obligations)
                counts["rejected_site_edits"] += n
            obligations,n = wrapper.certify(arm,name,record,labels)
            lines.extend(obligations)
            counts["rejected_caller_edits"] += n
    paired = list(collect.CASES) if pricing else ["divide","chain","guard"]
    for name in paired:
        lines.extend(wrapper.equivalent("A","B",name))
        counts["pairs"] += 1
    counts["distinct_images"] = len(images)
    counts["distinct_fragments"] = len(fragments)
    lines.append("end Checked.Runtime128")
    return "\n".join(lines)+"\n",dict(counts)


def review(data, pricing=False):
    proof,report = generate(data,pricing)
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        file = Path(tmp)/"Check.lean"
        file.write_text(proof)
        result = subprocess.run(["lean","-j2","-M2600","-DwarningAsError=true",file],
                                capture_output=True,text=True,timeout=300)
        if result.returncode:
            raise RuntimeError(result.stdout[-3000:] + result.stderr[-1500:])
        require("sorryAx" not in result.stdout,"unfinished proof")
        for kind,prefix in [("sites","certified_"),("images","caller_"),("pairs","equivalent_")]:
            actual = result.stdout.count("'Checked.Runtime128."+prefix)
            require(actual == report[kind],"incomplete proof " + kind)
    report["proof_sha256"] = hashlib.sha256(proof.encode()).hexdigest()
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pricing", action="store_true", help="compare to guarded reuse")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--rebuild", action="store_true")
    group.add_argument("--capture", type=Path, help="fresh output path for independent host capture")
    args = parser.parse_args()
    TEMP.mkdir(parents=True,exist_ok=True)
    trees = {"A":TEST,"B":collect.WORK/"pricing"} if args.pricing else {"A":BASE,"B":TEST}
    if args.capture:
        require(not args.capture.exists(),"use fresh path")
        retained = collect.series(trees)
        with args.capture.open("x") as stream:
            json.dump(retained,stream,sort_keys=True,indent=2)
            stream.write("\n")
    else:
        path = "pricing.json" if args.pricing else "receipt.json"
        retained = json.loads((HERE/path).read_text())
    if args.rebuild:
        require(collect.series(trees) == retained, "rebuild changed")
    print(json.dumps(review(retained,args.pricing),indent=2,sort_keys=True))
