"""Check release counters, both emitted programs and control-flow lemmas."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from bench import ENV, ERC20, HERE, WORK, digest, revision, sha, source, verify
import check_contract as classes

A = "27aaeb132ccae23c08b6ce4db3dcca5d04576d08"
B = "e30c07e3c3ed2030d4c8e56f7342ac3b55a16166"


def load(name):
    return json.loads((HERE/(name+".json")).read_text())


def programs(rebuild):
    texts = []
    for name,tree,commit in (("before","products",A), ("after","balances",B)):
        text = (HERE/(name+".sierra")).read_text()
        if rebuild:
            root = WORK/"elisionrun"/tree
            assert revision(root)["commit"] == commit
            with tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp)/"program.sierra"
                cmd = [root/"target/release/cairo-compile", "-s", "-r", HERE/"move.cairo", output]
                subprocess.run(cmd,check=True,cwd=root,env=ENV,timeout=120)
                assert text == output.read_text()
        texts.append(text)
        for op in ("add","sub"):
            assert text.count(f"\nu128_overflowing_{op}(") == 2
        for op in ("min","max"):
            assert text.count(f"\nbounded_int_trim_{op}<u128>(") == 1
        for tag in (b"u256_add Overflow", b"u256_sub Overflow"):
            assert str(int.from_bytes(tag,"big")) in text
    assert texts[0].count("\nenum_match_v2<core::bool>(") == 2
    assert "core::bool" not in texts[1]
    assert [x for x in texts[0].splitlines() if x.startswith("move::move::")] == [
        x for x in texts[1].splitlines() if x.startswith("move::move::")]


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    aa, ab = load("control"),load("one")
    assert ab == load("two")
    assert aa["revisions"]["A"] == aa["revisions"]["B"] == ab["revisions"]["A"]
    assert (ab["revisions"]["A"]["commit"],ab["revisions"]["B"]["commit"]) == (A,B)
    assert aa["samples"][0] == ab["samples"][0] and not verify(aa)
    assert len(ab["samples"][0]["vm"]) == 11
    assert aa["project"] == ab["project"] == digest(HERE/"cairo_project.toml")
    assert aa["source"] == ab["source"] == sha(source(WORK/"base"))
    assert aa["erc20"] == ab["erc20"] == digest(WORK/"base"/ERC20)
    changes = verify(ab)
    assert len({n for n,k,x,y in changes})==9 and all(x>y for n,k,x,y in changes)
    assert {k:(x,y) for n,k,x,y in changes if n.endswith("::independent_amounts")} == {
        "steps":(2018,1530),"holes":(386,326),"gas":(243200,200600)}
    app = load("language")
    assert app == load("application")
    assert app["revisions"] == ab["revisions"]
    assert app["source"] == load("../language/one")["source"] and app["application"]
    assert len(app["samples"][0]["vm"]) == 146
    assert app["samples"][0] == load("../elision/products/language")["samples"][1] | {"arm":"A"}
    broad = verify(app)
    assert all(x>y for n,k,x,y in broad)
    assert {n for n,k,x,y in broad} == {"cairo_level_tests::erc20_test::test_erc20_transfer",
                                        "cairo_level_tests::multi_component_test::test_flow"}
    assert {k:(x,y) for n,k,x,y in broad if n.endswith("::test_erc20_transfer")} == {
        "steps":(321,307),"holes":(74,72),"gas":(244770,243350)}
    klass = load("erc20")
    assert aa["machine"] == ab["machine"] == app["machine"] == klass["machine"]
    assert klass[ERC20] == ab["erc20"]
    for arm in "AB":
        for key in ("commit","tree","cargo_lock"):
            assert klass["revisions"][arm][key] == ab["revisions"][arm][key]
    classes.check(klass)
    if args.rebuild:
        fresh = classes.compile_classes()
        assert fresh["samples"]==klass["samples"]
    programs(args.rebuild)
    report = subprocess.check_output(["lean","-M","710","-DwarningAsError=true",HERE/"ShortCircuit.lean"],
                                     text=True,timeout=120)
    assert "sorryAx" not in report and "_native" not in report
    for name in ("bypass","credit","debit"):
        assert f"ShortCircuit.{name}' depends on axioms" in report
    print(report)
    for row in changes+broad:
        print(*row)


if __name__=="__main__":
    main()
