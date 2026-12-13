"""Independently validate stack-loop translation, typed transfer and metering."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import checker
import collect
from collect import HERE, TEMP, TESTS, CONTROLS, digest
from program import compare, require


def source(case,a,b):
    p,e,t = checker.inputs(a,b)
    plan,code,prices = "plan_"+case, "code_"+case, "prices_"+case
    check = "certified_"+case
    price = "priced_"+case
    lines = [
        f"def {plan} : Plan := {p}", f"def {code} : Encoded := {e}", f"def {prices} : Prices := {t}",
        f"theorem {check} : Certified {plan} {code} :=",
        "  certify _ _ (by decide +kernel) (by decide +kernel)",
        f"theorem {price} : validPrices {plan} {code} {prices} = true ∧ PricingFacts {prices} :=",
        f"  ⟨by decide +kernel,pricing {plan} {code} _ (by decide +kernel)⟩",
        f"#print axioms {check}", f"#print axioms {price}",
    ]
    _,[(f,g)] = compare(a,b)
    [i] = [idx for idx,row in enumerate(f.rows) if row.op==f.recurse]
    n = len(f.params)
    header = i+n
    jump = header+i-1+n
    before = plan+".before"
    after = plan+".after"
    # Each edit keeps all other claims and source operands fixed.
    mutations = [
        f"results := {plan}.results.reverse",
        f"params := {plan}.params.reverse",
        f"idx := {i+1}",
        f"before := {before}.set {i+1} ⟨.ret,{plan}.results.reverse,[]⟩",
        f"after := {after}.eraseIdx {i}",
        f"after := {after}.eraseIdx {jump-1}",
        f"after := {after}.set {jump} ⟨.jump,[],[⟨some 1,[]⟩]⟩",
        f"after := {after}.set {header} (straight .disable [] [])",
        f"after := {after}.set {i} (straight (.rename 0) [0] [0])",
        f"after := {after}.set {i} (straight (.rename {f.params[0][1]}) [0] [0])",
    ]
    if case=="last":
        # Swap the inputs to two renames returning the same type. Neither
        # the operand set, type nor arity changes, only destination order.
        require(f.params[-2][1]==f.params[-1][1],"expected same-type transfer")
        ty = f.params[-1][1]
        x,y = f.rows[i].args[-2:]
        for end in (header,jump):
            first = f"straight (.rename {ty}) [{y}] [{f.params[-2][0]}]"
            second = f"straight (.rename {ty}) [{x}] [{f.params[-1][0]}]"
            mutations.append(f"after := ({after}.set {end-2} ({first})).set {end-1} ({second})")
    negative = []
    for edit in mutations:
        negative.append(f"({{ {plan} with {edit} }} : Plan).valid")
    for edit in [
        f"header := {code}.header+1", f"jumpPc := {code}.jumpPc+1",
        f"call := {code}.call.take 2",f"jump := {code}.jump.set 0 0",
        f"jump := {code}.jump.set 1 0",
        f"back := {{ {code}.back with inSlots := {code}.back.inSlots.reverse }}",
        f"first := {{ {code}.first with outSlots := [] }}",
        f"first := {{ {code}.first with ends := {code}.first.ends.set 0 0 }}",
    ]:
        negative.append(f"matchesCode {plan}.moves {{ {code} with {edit} }}")
    for mode in ("old","first","later"):
        m = prices+"."+mode
        for edit in ("cost := 0","refund := 0","fail := 0",f"words := {m}.words.set 1 0",
                     f"words := {m}.words.set 9 0"):
            negative.append(f"validPrices {plan} {code} {{ {prices} with {mode} := {{ {m} with {edit} }} }}")
    lines.extend("example : "+bad+" = false := by decide +kernel" for bad in negative)
    meters = [f.trace[1],g.trace[1],g.trace[header]]
    charges = [r["words"][row[1]+8] for r,row in zip([a,b,b],meters,strict=True)]
    require(0 < len(g.rows)-len(f.rows) <= collect.BUDGETS["B"],"budget violation")
    return lines,dict(rejected=len(negative),charges=charges)


def validate(data):
    require(data["revision"]["commit"]==collect.COMMIT,"revision changed")
    require(data["sources"]=={p:digest(HERE/p) for p in collect.SOURCES},"capture changed")
    require(data["cases"]==collect.sources(),"inputs changed")
    require(set(data["programs"])=={"A","B"},"wrong compiler pair")
    for records in data["programs"].values():
        require(set(records)==set(TESTS+CONTROLS),"incomplete capture")
    require(data["samples"]==[collect.sample(k,data["programs"][k]) for k in "ABBA"],
            "invalid repeated capture")


def review(data):
    validate(data)
    lines = [(HERE/p).read_text() for p in ("Transfer.lean","Checker.lean","Meter.lean")]
    lines += ["namespace Checked.Tail","set_option maxHeartbeats 3000000"]
    stats = {}
    for case in TESTS+CONTROLS:
        a,b = [data["programs"][arm][case] for arm in "AB"]
        counts = dict(words=[len(r["words"]) for r in (a,b)],
                      stmts=[len(r["trace"]) for r in (a,b)])
        if case in TESTS:
            proof,extra = source(case,a,b)
            counts.update(extra)
            lines.extend(proof)
        else:
            _,changes = compare(a,b)
            require(not changes and all(a[key]==b[key] for key in ("words","casm","hints")),
                    "control changed")
        stats[case] = counts
    lines.append("end Checked.Tail")
    text = "\n".join(lines)+"\n"
    TEMP.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        path = Path(tmp)/"Tail.lean"
        path.write_text(text)
        proc = subprocess.run(["lean","-M2600","-j2","-DwarningAsError=true",path],
                              capture_output=True,text=True,timeout=300)
        if proc.returncode!=0:
            raise RuntimeError(proc.stdout[-2500:]+proc.stderr[-1500:])
        require("sorryAx" not in proc.stdout,"unfinished proof")
        for case in TESTS:
            for goal in ("certified","priced"):
                require("'Checked.Tail."+goal+"_"+case+"'" in proc.stdout,"missing theorem")
    return dict(cases=stats,rejected=sum(s.get("rejected",0) for s in stats.values()),
                proof_sha256=hashlib.sha256(text.encode()).hexdigest())


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild",action="store_true")
    args = parser.parse_args()
    retained = json.loads((HERE/"receipt.json").read_text())
    if args.rebuild:
        require(collect.collect()==retained,"rebuild changed")
    print(json.dumps(review(retained),sort_keys=True,indent=2))
