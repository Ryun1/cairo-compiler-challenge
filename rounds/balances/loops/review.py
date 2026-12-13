"""Check paired release counters and replay both decoded paths with Lean."""
import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

from examples import HERE, source
import decode
from measure import ENV, WORK, digest, revision, verify

A = "e30c07e3c3ed2030d4c8e56f7342ac3b55a16166"
B = "dfe79e0400a8cb6c2f32cea0ff60bbcca09104c5"
CASM = {
    "balances": "8e658c2230828d04cef5f0104870823c2e8bcf6ad77a594eccdc9ccbc58eb941",
    "tails": "04e682846c738c9264da366221e19a9420459226c5d84ce76b37e553414c1fee",
}


def load(name):
    return json.loads((HERE/(name+".json")).read_text())


def changes(data, total, better):
    assert len(data["samples"][0]["vm"]) == total
    diff = verify(data)
    assert len({n for n,k,x,y in diff}) == better
    assert all(x > y for n,k,x,y in diff)
    return diff


def compare(diff, name):
    return {k:(x,y) for n,k,x,y in diff if n.endswith("::"+name)}


def rebuild(tree, commit):
    root = WORK/"elisionrun"/tree
    assert revision(root)["commit"] == commit
    with tempfile.TemporaryDirectory() as tmp:
        raw, named, casm = [Path(tmp)/name for name in ("raw","named","casm")]
        compile_tool = root/"target/release/cairo-compile"
        src = HERE/"batch.cairo"
        for cmd in ([compile_tool, "-s", "-r", src, named],
                    [compile_tool, "-s", src, raw],
                    [root/"target/release/sierra-compile", raw, casm]):
            subprocess.run(cmd, cwd=root, env=dict(ENV, PRINT_CASM_BYTECODE_OFFSETS="1"),
                           check=True, timeout=120)
        assert named.read_bytes() == (HERE/(tree+".sierra")).read_bytes()
        assert casm.read_bytes() == (HERE/(tree+".casm")).read_bytes()


def mutations(text, arm):
    # Delete each outbound copy instruction or change its input or target.
    lines = text.splitlines(keepends=True)
    lo = 389 if arm else 385
    hi = 366 if arm else 361
    for i, line in enumerate(lines):
        if " // " not in line:
            continue
        op, pc = line.split(" // ")
        if not (353 <= int(pc) <= hi or lo <= int(pc) <= 402):
            continue
        yield "".join(lines[:i]+lines[i+1:])
        for m in re.finditer(r"-?[0-9]+|\bap\b|\bfp\b", op):
            part = m.group()
            replacement = {"ap":"fp", "fp":"ap"}.get(part)
            if replacement is None:
                replacement = str(int(part)+1)
            change = line[:m.start()]+replacement+line[m.end():]
            yield "".join(lines[:i]+[change]+lines[i+1:])


def programs(again):
    assert (HERE/"batch.cairo").read_text()[4:] in (HERE.parents[1]/"language/workloads.cairo").read_text()
    signatures = []
    rejected = 0
    for arm,(tree,commit) in enumerate((("balances",A),("tails",B))):
        if again:
            rebuild(tree,commit)
        text = (HERE/(tree+".sierra")).read_text()
        signatures.append([s for s in text.splitlines() if s.startswith("batch::")])
        assert len(signatures[-1]) == 4
        for op,count in (("withdraw_gas",3), ("u128_overflowing_sub",3), ("u128_overflowing_add",2),
                         ("function_call<user@batch::batch::batch_transfer::{loop#0}>",2+arm)):
            assert text.count("\n"+op+"(") == count
        for tag in (b"u256_add Overflow",b"u256_sub Overflow",b"Out of gas"):
            assert str(int.from_bytes(tag,"big")) in text
        path = HERE/(tree+".casm")
        assert digest(path) == CASM[tree]
        actual = path.read_text()
        reference = decode.decode(actual,arm)
        for mutated in set(mutations(actual,arm)):
            try:
                different = decode.decode(mutated,arm) != reference
            except (AssertionError,ValueError,KeyError):
                different = True
            assert different, next((a,b) for a,b in zip(actual.splitlines(),mutated.splitlines()) if a!=b)
            rejected += 1
    assert signatures[0] == signatures[1]
    print("Rejected changes to decoded tails", rejected)
    lean = HERE/"Tail.lean"
    recorded = lean.read_text().split("-- BEGIN DECODED\n")[1].split("-- END DECODED")[0]
    assert recorded == decode.records(HERE)
    report = subprocess.check_output(["lean","-M","710","-DwarningAsError=true",lean],
                                     text=True,timeout=120)
    assert "sorryAx" not in report and "_native" not in report
    for theorem in ("tail","prefixes","records","budget"):
        assert f"Tail.{theorem}' depends on axioms" in report
    print(report)


def receipts():
    aa, ab = load("control"), load("one")
    assert ab == load("two")
    assert aa["revisions"]["A"] == aa["revisions"]["B"] == ab["revisions"]["A"]
    assert aa["source"] == ab["source"] == hashlib.sha256(source().encode()).hexdigest()
    assert (ab["revisions"]["A"]["commit"],ab["revisions"]["B"]["commit"]) == (A,B)
    assert aa["samples"][0] == ab["samples"][0] and not verify(aa)
    transfer = changes(ab,44,30)
    assert all("transfer_256" not in n and k in ("steps","holes","gas") for n,k,x,y in transfer)
    assert compare(transfer,"transfer_128_success_7") == {
        "steps":(3663,3181),"holes":(149,51),"gas":(387910,338730)}
    app = load("language")
    assert app == load("application")
    assert app["source"] == load("../language")["source"] and app["application"]
    assert app["samples"][0] == load("../language")["samples"][1] | {"arm":"A"}
    broad = changes(app,146,3)
    assert all("::batch_transfer_" in n for n,k,x,y in broad)
    assert compare(broad,"batch_transfer_96") == {
        "steps":(3504,2940),"holes":(285,97),"gas":(373300,315020)}
    prices = load("pricing")
    combined = load("overall_one")
    assert combined == load("overall_two")
    old = load("../../elision/products/overall_one")
    assert combined["source"] == prices["source"] == old["source"]
    assert aa["machine"] == ab["machine"] == app["machine"] == prices["machine"] == combined["machine"]
    assert ab["revisions"] == app["revisions"] == prices["revisions"]
    assert combined["revisions"]["A"] == old["revisions"]["A"]
    assert combined["revisions"]["B"] == prices["revisions"]["B"]
    assert combined["samples"][0] == old["samples"][0]
    assert combined["samples"][1] == prices["samples"][1]
    invoice = changes(prices,49,7)
    assert compare(invoice,"invoice_96") == {
        "steps":(3393,2829),"holes":(190,2),"gas":(374690,316410)}
    overall = verify(combined)
    assert len({n for n,k,x,y in overall if k=="steps" and x>y}) == 39
    assert [(n,k,x,y) for n,k,x,y in overall if y>x] == [("cases::cases::chains","holes",1,81)]
    assert compare(overall,"invoice_96") == {
        "steps":(17784,2829),"builtin.range_check_builtin":(4511,480),
        "holes":(382,2),"gas":(2116120,316410)}
    for row in broad+invoice:
        print(*row)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild",action="store_true")
    programs(parser.parse_args().rebuild)
    receipts()
