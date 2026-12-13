"""Replay local flow proofs and cross-check supplementary receipts."""
import json
from statistics import median
from pathlib import Path
import sys
import subprocess

import compile as cold
import core
import diagnostics
import recompile
import transport
import widths
import refresh
import stack
from measure import HERE, WORK, digest, verify
import challenge
import combined_edits
import footprint
import divisor
import hashes
import names
import payments
import runtime_staking
import shared
import short
import signature
import split
import summary
import residue
import direct
import classes
import class_times
import scarb
import scaling
import limb_stress
import replay_limbs
import staking
import staking_edit


def load(name):
    return json.loads((HERE / (name + ".json")).read_text())


def main():
    fixed = load("one")
    app = load("applications")
    branch = load("branches")
    for receipt in (app, branch):
        if receipt["source"] != digest(HERE / "fees.cairo"):
            raise ValueError("Workload changed")
    if app["machine"] != fixed["machine"]:
        raise ValueError("Host mismatch")
    expected = fixed["revisions"]["B"]
    if app["revisions"]["B"]["tool"] != expected["executables"]["cairo-test"]:
        raise ValueError("Wrong application binary")
    for field in ("commit", "tree", "cargo_lock"):
        if any(rev[field] != expected[field] for rev in (branch["compiler"], app["revisions"]["B"])):
            raise ValueError("Different candidate")
        if app["revisions"]["A"][field] != load_previous()[field]:
            raise ValueError("Wrong previous fork")
    lean = subprocess.check_output(["lean", "-DwarningAsError=true", HERE/"Flow.lean"], text=True)
    if lean != app["proof"] or "sorryAx" in lean:
        raise ValueError("Unexpected axioms")
    subprocess.run([sys.executable, HERE/"branches.py", "--replay", HERE/"branches.json"], check=True)
    if any(len(s["vm"]) != 93 for s in app["samples"]):
        raise ValueError("Missing application test")
    for change in verify(app):
        print(*change)
    for name, source in [("latency", "edit.rs"), ("pilot", "late.rs")]:
        record = load(name)
        if record["machine"] != fixed["machine"] or record["source"] != digest(HERE/source):
            raise ValueError("Latency driver or host differs")
        for mode in ("managed", "disk"):
            runs = [r for r in record["samples"] if r["mode"] == mode]
            if "".join(r["arm"] for r in runs) != "ABBA":
                raise ValueError("Missing ABBA samples")
            for file in ("contracts/hello_starknet.cairo", "utils.cairo"):
                series = [r["edit_ns"][file] for r in runs]
                if any(len(x) != 32 or min(x) <= 0 for x in series):
                    raise ValueError("Incomplete timings")
                print(name, mode, file, *(round(median(x)/1e6, 2) for x in series))

    for name in ("refresh", "refresh-repeat"):
        data = load(name)
        if data["machine"] != fixed["machine"] or data["revision"] != load("refresh")["revision"]:
            raise ValueError("Refresh revision or host differs")
        refresh.review(data)
    subprocess.run(["lean", "-DwarningAsError=true", HERE/"Refresh.lean"], check=True)
    guard = load("guard-one")["revisions"]["B"]
    versions = {
        "chain-pilot": (11, "Chains", "385c69631", "e039bb68a"),
        "chain-final": (98, "Chains", "385c69631", "8ff94cd75"),
        "typed": (103, "Mixed", "385c69631", "6dc8c9256"),
        "guards": (108, "Guards", "6dc8c9256", "1749f3617"),
    }
    versions.update({
        "cumulative": (108, "Guards", "f8bc09b8f", "0f59ef6ec"),
        "meet-cumulative": (108, "Guards", "f8bc09b8f", "78041d1f1"),
        "names-vm": (108, "Guards", "f8bc09b8f", "aa1ccf33d"),
        "shared-vm": (108, "Guards", "aa1ccf33d", "21f6122dc"),
        "strict-cumulative": (108, "Guards", "f8bc09b8f", "bf363e9e0"),
        "runtime-cumulative": (108, "Guards", "f8bc09b8f", "8d593945c"),
        "budget-cumulative": (108, "Guards", "f8bc09b8f", "0068638b6"),
        "application-cumulative": (108, "Guards", "f8bc09b8f", "9b9d9d6cd"),
        "divisor-cumulative": (108, "Guards", "f8bc09b8f", "5a8e6a2ef"),
        "cse-vm": (108, "Guards", "78041d1f1", "ae3d2806f"),
    })
    pins = {}
    for name, (count, proof, left, right) in versions.items():
        data = load(name)
        if data["machine"] != fixed["machine"] or any(len(r["vm"]) != count for r in data["samples"]):
            raise ValueError(f"Host or suite differs for {name}")
        for key, commit in [("A",left),("B",right)]:
            pin = data["revisions"][key]
            if not pin["commit"].startswith(commit) or pins.setdefault(commit,pin) != pin:
                raise ValueError("Compiler mismatch")
        if any(digest(HERE/k) != h for k,h in data["inputs"].items()):
            raise ValueError("Changed input")
        text = subprocess.check_output(["lean","-DwarningAsError=true", HERE/(proof+".lean")],text=True)
        if "sorryAx" in text or text != data["proof"]:
            raise ValueError("Proof mismatch")
        for change in verify(data):
            print(name,*change)
    for key, ref in [("385c69631",expected),("1749f3617",guard)]:
        if pins[key]["binary"] != ref["executables"]["cairo-test"] or pins[key]["tree"] != ref["tree"]:
            raise ValueError("Different build from fixed comparison")
    lib = load("core")
    if lib["machine"] != fixed["machine"] or lib["revisions"] != load("guards")["revisions"]:
        raise ValueError("Corelib did not use the comparison builds")
    for change in core.review(lib):
        print(*change)
    for name in ("stack-one", "stack-two"):
        data = load(name)
        if data["machine"] != fixed["machine"] or data["revisions"] != load("stack-one")["revisions"]:
            raise ValueError("Stack program revision or host differs")
        if data["revisions"]["A"]["commit"] != guard["commit"]:
            raise ValueError("Wrong stack control")
        stack.review(data)
    review_extended(fixed, pins)


def review_extended(fixed, pins):
    def compare(name, left, right, replay):
        data = load(name)
        if data["machine"] != fixed["machine"]:
            raise ValueError(f"Different host for {name}")
        for arm, commit in zip("AB", (left, right)):
            rev = data["revisions"][arm]
            known = pins.setdefault(commit,rev)
            if not rev["commit"].startswith(commit) or any(
                rev[key] != known[key] for key in ("commit","tree","cargo_lock")
            ):
                raise ValueError(f"Wrong compiler for {name}")
            if name=="transport":
                if rev["binary"]!=load("cse")["revisions"][arm]["tools"]["compiler"]:
                    raise ValueError("Different cairo-compile for transport")
            elif "binary" in rev and known.setdefault("binary",rev["binary"]) != rev["binary"]:
                raise ValueError(f"Compiler executable mismatch in {name}")
        print(name)
        replay(data)

    for label in ("Demand", "Meet", "Pair", "Keys", "Shared", "Names", "Divisor", "Limbs"):
        text = subprocess.check_output(["lean","-DwarningAsError=true",HERE/(label+".lean")],text=True)
        if not text or "sorryAx" in text:
            raise ValueError("Incomplete proof")
        print(text.strip())
    for name, left, right in [
        ("names-compile","78041d1f1","aa1ccf33d"),
        ("whole","f8bc09b8f","21f6122dc"),
        ("demand","1681c63fb","7b828f330"),
        ("meet","7b828f330","78041d1f1"),
        ("combined","1681c63fb","78041d1f1"),
        ("timing-repeat","1681c63fb","78041d1f1"),
        ("cse","78041d1f1","ae3d2806f"),
    ]:
        compare(name,left,right,cold.review)
    for name, left, right in [
        ("demand-core","1681c63fb","7b828f330"),
        ("meet-core","7b828f330","78041d1f1"),
        ("meet-all-core","f8bc09b8f","78041d1f1"),
        ("refine-core","78041d1f1","0f59ef6ec"),
        ("cse-core","78041d1f1","ae3d2806f"),
    ]:
        compare(name,left,right,core.review)
        for arm, commit in zip("AB",(left,right)):
            binary = load(name)["revisions"][arm]["binary"]
            if pins[commit].setdefault("binary",binary) != binary:
                raise ValueError("Corelib build mismatch")
    compare("names","78041d1f1","aa1ccf33d",names.review)
    compare("combined-edits","78041d1f1","aa1ccf33d",combined_edits.review)
    compare("staking","f8bc09b8f","aa1ccf33d",staking.review)
    compare("shared-staking","aa1ccf33d","21f6122dc",staking.review)
    compare("strict-staking","f8bc09b8f","bf363e9e0",runtime_staking.review)
    compare("runtime-staking","f8bc09b8f","8d593945c",runtime_staking.review)
    record = load("staking-edit")
    if record["machine"]!=fixed["machine"] or record["project"]!=load("staking")["project"] or any(
        record["revision"][k]!=pins["aa1ccf33d"][k] for k in ("tree","commit","cargo_lock")
    ):
        raise ValueError("Different staking build")
    staking_edit.review(record)
    compare("names-core","78041d1f1","aa1ccf33d",core.review)
    compare("shared-core","aa1ccf33d","21f6122dc",core.review)
    compare("shared","aa1ccf33d","21f6122dc",shared.review)
    pilot = load("pair-pilot")
    if (pilot["base"]["commit"]!=pins["21f6122dc"]["commit"] or
            "86 passed; 1 failed" not in pilot["report"] or
            "test_validate_gas_cost" not in pilot["report"]):
        raise ValueError("Wrong rejected pilot")
    for name,right in [
        ("keys","82d1f0ad8"),("scoped","a4b00fd4d"),("static","1d85b3366"),
        ("unroll","c968d9fe3"),("strict","bf363e9e0"),("runtime","8d593945c"),
    ]:
        left = "f8bc09b8f" if name in ("strict","runtime") else "21f6122dc"
        compare(name,left,right,payments.review)
        if load(name)["upstream"]!=load("keys")["upstream"]:
            raise ValueError("Unexpected payment contract")
        compare(name+"-core",left,right,core.review)
        if name in ("unroll","strict","runtime"):
            compare(name+"-size","21f6122dc",right,footprint.review)
    compare("isolated","21f6122dc","8d593945c",payments.review)
    compare("hashes","21f6122dc","1d85b3366",hashes.review)
    compare("runtime-hashes","21f6122dc","8d593945c",hashes.review)
    compare("short","f8bc09b8f","8d593945c",short.review)
    compare("hashloops","f8bc09b8f","45507c1ff",signature.review)
    compare("runtime-sig","f8bc09b8f","8d593945c",signature.review)
    if load("runtime-sig")["inputs"]!=load("hashloops")["inputs"]:
        raise ValueError("Different signature sources")
    branch = load("runtime-branches")
    if branch["source"]!=digest(HERE/"fees.cairo") or any(
        branch["compiler"][k]!=pins["8d593945c"][k] for k in ("tree","commit","cargo_lock")
    ):
        raise ValueError("Wrong final CASM receipt")
    subprocess.run([sys.executable,HERE/"branches.py","--replay",HERE/"runtime-branches.json"],check=True)
    compare("divisor","8d593945c","5a8e6a2ef",divisor.review)
    compare("divisor-size","21f6122dc","5a8e6a2ef",footprint.review)
    for label,right in (("divisor","5a8e6a2ef"),("latehash","626794730")):
        compare(label+"-vm","f8bc09b8f",right,payments.review)
        compare(label+"-sig","f8bc09b8f",right,signature.review)
        compare(label+"-staking","f8bc09b8f",right,runtime_staking.review)
    compare("latehash-hashes","21f6122dc","626794730",hashes.review)
    compare("divisor-core","f8bc09b8f","5a8e6a2ef",core.review)
    compare("limbs","5a8e6a2ef","1df6d1aae",lambda d: divisor.review(d,True))
    compare("limbs-sig","f8bc09b8f","1df6d1aae",signature.review)
    previous = "f8bc09b8f"
    compare("limb-stress",previous,"9b9d9d6cd",limb_stress.review)
    replay = load("budget-stress")
    if replay["compiler"]!=pins["0068638b6"]:
        raise ValueError("Unexpected arithmetic build")
    replay_limbs.review(replay)
    for experiment in ("direct","direct-repeat"):
        compare(experiment,previous,"0068638b6",direct.review)
    for arm in "AB":
        if load("direct")["fresh"][arm]["outputs"]!=load("direct-repeat")["fresh"][arm]["outputs"]:
            raise ValueError("Fresh builds disagree across edit experiments")
    compare("scaling",previous,"0068638b6",scaling.review)
    if load("scaling")!=load("scaling-repeat"):
        raise ValueError("ERC20 call scaling did not repeat")
    compare("scarb",previous,"0068638b6",scarb.review)
    compare("class-times",previous,"0068638b6",class_times.review)
    compare("budget-classes",previous,"0068638b6",classes.review)
    if any(c["unsupported"] is not None for s in load("budget-classes")["samples"]
           for c in s["classes"].values()):
        raise ValueError("A contract failed the pinned libfunc compatibility check")
    if load("application-repeat")!=load("application") or load("application-sig-repeat")!=load("application-sig"):
        raise ValueError("Repeated execution differs")
    for label,final in [("application","9b9d9d6cd"),("budget","0068638b6")]:
        for name,check in [
            ("" if label=="application" else "-vm",payments.review),("-sig",signature.review),
            ("-short",short.review),("-core",core.review),
            ("-staking",runtime_staking.review),("-divisor",divisor.review),
            ("-limbs",lambda d: divisor.review(d,True)),
        ]:
            compare(label+name,previous,final,check)
        compare(label+"-hashes","21f6122dc",final,hashes.review)
        compare(label+"-size","21f6122dc",final,footprint.review)
        fixed_build = load(label+"-one")["revisions"]["B"]["executables"]
        for suffix in ("-branches","-split","-residue"):
            receipt = load(label+suffix)
            if any(receipt["compiler"][k]!=pins[final][k] for k in ("tree","commit","cargo_lock")):
                raise ValueError("Wrong proof build")
            for tool,h in receipt["compiler"].get("tools",{}).items():
                if h!=fixed_build[tool]:
                    raise ValueError("Different code generator")
        if load(label+"-branches")["source"]!=digest(HERE/"fees.cairo"):
            raise ValueError("Changed branch workload")
        subprocess.run([sys.executable,HERE/"branches.py","--replay",HERE/(label+"-branches.json")],check=True)
        split.review(load(label+"-split"))
        residue.review(load(label+"-residue"))
        print(summary.run(label))
    final_sig = load("budget-sig")
    for name in ("hashloops","runtime-sig","latehash-sig","divisor-sig","limbs-sig","application-sig"):
        sig = load(name)
        if sig["inputs"]!=final_sig["inputs"] or any(
            sig[mode][0]!=final_sig[mode][0] for mode in signature.MODES
        ):
            raise ValueError("Different signature baseline")
    compare("transport","78041d1f1","ae3d2806f",transport.review)
    compare("widths","78041d1f1","0f59ef6ec",widths.review)
    compare("diagnostics","78041d1f1","e2b2958de",diagnostics.review)
    for filename,h in load("diagnostics")["sources"].items():
        if h != digest(HERE/filename):
            raise ValueError("Different diagnostics driver")
    for name in ("recompile","estimate"):
        rec = load(name)
        if rec["machine"] != fixed["machine"] or any(
            rec["revision"][k] != pins["78041d1f1"][k] for k in ("commit","tree","cargo_lock")
        ):
            raise ValueError(f"Wrong revision for {name}")
    recompile.review(load("recompile"))
    est = load("estimate")
    if est["instrument"] != digest(HERE/"estimate.py") or est["sierra"] != load(
        "combined")["samples"][0]["programs"]["starknet"]["sha256"]:
        raise ValueError("Instrumentation changed")
    if [r["estimates"] for r in est["samples"]] != [0,4087,4087,0]:
        raise ValueError("Different estimator count")

    for prefix,commit in [("","385c69631"),("guard-","1749f3617"),
                          ("refine-","0f59ef6ec"),("meet-","78041d1f1"),
                          ("names-","aa1ccf33d"),("shared-","21f6122dc"),
                          ("strict-","bf363e9e0"),("runtime-","8d593945c"),
                          ("application-","9b9d9d6cd"),("budget-","0068638b6")]:
        rec = load(prefix+"one")["revisions"]["B"]
        if rec["commit"] != pins[commit]["commit"] or rec["executables"]["cairo-test"] != pins[commit]["binary"]:
            raise ValueError("Different fixed screen")
        try:
            challenge.qualify([HERE/(n+".json") for n in ("control",prefix+"one",prefix+"two")])
        except SystemExit as exc:
            if not str(exc).startswith("Hold for review."):
                raise
            print(prefix, str(exc))


def load_previous():
    return json.loads((HERE.parent/"incremental/one.json").read_text())["revisions"]["B"]


if __name__ == "__main__":
    main()
