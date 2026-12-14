"""Validate arithmetic from the actual Equinox release, offline."""

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

from locate import locate, render
from snapshot import ARTIFACT, HERE, ROOT, read, require

sys.path.insert(1, str(ROOT / "settleproof"))
import settle
from dynamic_window import deref, from_row, register
from verify_dynamic import check_proof, constant_term

sys.path.insert(1, str(ROOT / "balanceproof"))
import images
import prove

DIGEST = "49b85ebace60aa4a4f241c73bc37e48f9b4f24b1960711445db4d9b20b8be4bd"
PRE = """import Route
import Scope
import Settlement

open Release
set_option maxRecDepth 8192
set_option maxHeartbeats 3000000
"""


def artifacts():
    require(
        hashlib.sha256(ARTIFACT.read_bytes()).hexdigest() == DIGEST, "capture changed"
    )
    capture = read()
    app = ROOT / "equinox" / "app-one.json"
    if app.exists():
        info = json.loads(app.read_text())["revisions"]["B"]
        require(
            info == {**capture["revision"], "binary": capture["tools"]["cairo-test"]},
            "release drift",
        )
    data = {k: v["data"] for k, v in capture["results"].items()}
    stake = json.loads((ROOT / "regions/fullratio/project.json").read_text())["runs"][
        "B"
    ]["classes"][data["staking"]["name"]]
    bill = json.loads((ROOT / "regions/linerates/billing.json").read_text())["trials"][
        1
    ]["samples"][1]["contract"]
    for x, h, w in (
        (data["staking"], stake["hash"], stake["words"]),
        (data["billing"], bill["compiled_hash"], bill["bytecode"]),
    ):
        require(
            x["hash"] == h and len(x["class"]["bytecode"]) == w, "prior class mismatch"
        )
    prior = images.load()["runs"]["balanceform"]
    require(prior == data["balances"], "integrated standalone compilation changed")
    return data


def section(selected):
    a = selected.record["class"]
    words = [int(w, 16) for w in a["bytecode"]]
    hints = a["hints"]
    dynamic = {}
    fixed = {}
    for row in selected.record["rows"]:
        pc = row["pc"]
        if selected.contains(pc):
            require(pc not in dynamic and pc not in fixed, "duplicate window")
            if row["refs"][2].isdecimal():
                fixed[pc] = constant_term(row, words, hints)
            else:
                dynamic[pc] = from_row(row, words, hints)
    recipes = {}
    for pc, groups in hints:
        if not selected.contains(pc):
            continue
        require(pc not in recipes, "duplicate hint")
        [record] = groups
        [op] = record
        h = record[op]
        if pc in fixed:
            value = f".fixed ({fixed[pc]})"
        elif op == "TestLessThanOrEqual" and set(h["rhs"]) == {"Deref"}:
            require(set(h) == {"lhs", "rhs", "dst"}, "gas hint shape")
            value = f".lowerBound {settle.previous.immediate(h['lhs'])} {deref(h['rhs']).lean()} {register(h['dst']).lean()}"
        else:
            value = settle.previous.recipe(pc, record, dynamic)
        recipes[pc] = value
    require(dynamic.keys() | fixed.keys() <= recipes.keys(), "missing hint")
    return selected.segments, recipes


def image_text(selection):
    segments, recipes = section(selection)
    chunks = render(f"⟨{p},{render(v)}⟩" for p, v in segments.items())
    sites = render(f"({p},{r})" for p, r in recipes.items())
    return f"⟨{chunks},{sites}⟩"


def program(data):
    source = PRE
    labels = set()
    for name, index, earlier, ns, condition in (
        ("staking", 392, settle.previous.capture, "Weight", "stakers"),
        ("billing", 9, settle.capture, "Settle", "billing"),
    ):
        chosen = locate(data[name], index)
        pieces, records = section(chosen)
        require((pieces, records) == earlier(), "changed absolute placement or payload")
        actual = image_text(chosen)
        print(
            name,
            chosen.path,
            "words",
            sum(map(len, pieces.values())),
            "hints",
            len(records),
            flush=True,
        )
        source += f"""
namespace {name}
def header : Header := {chosen.header}
def image : {ns}.Image := {actual}

theorem bound : {condition} header ∧ {ns}.Certified image :=
  ⟨by decide +kernel,
   {ns}.certify _ (by decide +kernel) (by decide +kernel) (by decide +kernel)⟩

theorem movedCall : {condition} (retarget header) = false := by decide +kernel
theorem wrongType : {condition} (retype header) = false := by decide +kernel
#print axioms bound
#print axioms movedCall
#print axioms wrongType
end {name}
"""
        labels.update(name + "." + t for t in ("bound", "movedCall", "wrongType"))
    return source, labels


def foundation(root):
    settle.foundation(root)
    for module, names in (
        ("Meter", {"account", "bounded", "peak"}),
        ("Scope", {"certify"}),
    ):
        check_proof(
            root,
            ROOT / "stakeproof" / (module + ".lean"),
            {"Weight." + v for v in names},
        )
    check_proof(root, HERE / "Route.lean", set())


def review(emit):
    data = artifacts()
    functions, names = program(data)
    balances, labels, _ = prove.bundle("balanceform", data["balances"])
    if emit:
        emit.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        root = emit or Path(tmp)
        for file, text, expected, build in (
            ("Contracts", functions, names, foundation),
            ("Balances", balances, labels, prove.foundation),
        ):
            path = root / (file + ".lean")
            path.write_text(text)
            print(file, hashlib.sha256(path.read_bytes()).hexdigest(), flush=True)
            if not emit:
                build(root)
                check_proof(root, path, expected)
    print("emitted" if emit else "accepted")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--emit", type=Path)
    review(cli.parse_args().emit)
