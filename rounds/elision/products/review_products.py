"""Review the paired counters and instantiate Lean on one exact CASM template."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

import bench_products
import review_runtime
from measure import ENV, WORK, revision, verify

HERE = Path(__file__).resolve().parent
A = review_runtime.B
B = "27aaeb132ccae23c08b6ce4db3dcca5d04576d08"

# Entry stack is RC, x, y, caller FP, return PC. Relative to the initial
# AP the cells are product, q, r, shifted r, q*mul, RC+3, Ok, low, high.
# This recognizer intentionally refuses any layout/instruction change.
SHAPE = """[ap + 0] = [fp + -4] * [fp + -3], ap++;
%{ (memory[ap + 0], memory[ap + 1]) = divmod(memory[ap + -1], #) %}
[ap + 1] = [[fp + -5] + 0], ap++;
[ap + 1] = [ap + 0] + #, ap++;
[ap + 0] = [[fp + -5] + 1], ap++;
[ap + -3] = [[fp + -5] + 2], ap++;
[ap + -1] = [ap + -4] * #;
[ap + -5] = [ap + -1] + [ap + -3];
[ap + 0] = [fp + -5] + #, ap++;
[ap + 0] = #, ap++;
[ap + 0] = [ap + -6], ap++;
[ap + 0] = #, ap++;
ret;
"""
PATTERN = re.compile(r"(0|[1-9][0-9]{0,76})".join(map(re.escape, SHAPE.split("#"))))


def extract(text):
    match = PATTERN.fullmatch(text)
    if match is None:
        raise ValueError("CASM outside the accepted shape")
    d, bump, mul, rc, tag, high = map(int, match.groups())
    if (d, bump, mul, rc, tag, high) != (100, 2**128-100, 100, 3, 0, 0):
        raise ValueError("Changed constraint, hint, pointer or result")
    return f"""
namespace Elision
theorem actual (x y q r : Nat) (hx : x < Half) (hy : y < Half) :
    accepts x y q r {bump} {mul} ↔
    q = x*y/{d} ∧ r = x*y%{d} ∧ {rc} = 3 ∧ {tag} = 0 ∧ {high} = 0 := by
  simp only [and_true, eq_self]
  exact extracted x y q r hx hy
#print axioms actual
end Elision
"""


def mutations(text):
    lines = text.splitlines(keepends=True)
    for i in range(len(lines)):
        yield "".join(lines[:i]+lines[i+1:])
        yield "".join(lines[:i+1]+lines[i:])
        if i:
            yield "".join(lines[:i-1]+[lines[i],lines[i-1]]+lines[i+1:])
    for m in re.finditer(r"-?[0-9]+|\bap\b|\bfp\b|\*|\+", text):
        replacements = {"ap":"fp", "fp":"ap", "*":"+", "+":"*"}
        old = m.group()
        new = replacements[old] if old in replacements else str(int(old)+1)
        yield text[:m.start()]+new+text[m.end():]


def compile_again(tree, commit):
    root = WORK / "elisionrun" / tree
    assert revision(root)["commit"] == commit
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        named, raw, casm = [folder / f for f in ("named.sierra","raw.sierra","body.casm")]
        compile_tool = root / "target/release/cairo-compile"
        src = HERE / "scaled.cairo"
        for cmd in ([compile_tool, "-s", "-r", src, named],
                    [compile_tool, "-s", src, raw],
                    [root / "target/release/sierra-compile", raw, casm]):
            subprocess.run(cmd, cwd=root, env=ENV, check=True, timeout=120)
        assert named.read_text() == (HERE/(tree+".sierra")).read_text()
        assert casm.read_text() == (HERE/(tree+".casm")).read_text()


def check_codegen():
    before, after = [(HERE/(name+".sierra")).read_text() for name in ("runtime","products")]
    signature = ("scaled::scaled::scale@F0([0]: RangeCheck, [1]: u64, [2]: u64) -> "
                 "(RangeCheck, core::panics::PanicResult::<(core::integer::u256,)>);")
    assert signature in before and signature in after
    assert before.count("\nu128_mul_guarantee_verify(") == 2
    assert before.count("\nu128_guarantee_mul(") == before.count("\nu256_safe_divmod(") == 1
    assert all(x not in after for x in ("guarantee","u256_safe_divmod","function_call"))
    assert after.count("\nbounded_int_mul<u64, u64>(") == 1
    assert after.count("\nbounded_int_div_rem<u128, BoundedInt<100, 100>>(") == 1
    text = (HERE/"products.casm").read_text()
    record = extract(text)
    invalid = set(mutations(text))
    for changed in invalid:
        try:
            extract(changed)
        except ValueError:
            continue
        raise AssertionError("CASM mutation escaped")
    print("Rejected mutations", len(invalid))
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"ProductReplay.lean"
        path.write_text((HERE/"Products.lean").read_text()+record)
        report = review_runtime.lean(path)
    for theorem in ("layout","extracted","actual"):
        assert f"Elision.{theorem}' depends on axioms" in report


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    if args.rebuild:
        for tree, commit in (("runtime",A), ("products",B)):
            compile_again(tree,commit)
    check_codegen()
    changes = review_runtime.receipts(HERE,A,B,bench_products.bench)
    assert len({n for n,k,x,y in changes}) == 9 and all(x>y for n,k,x,y in changes)
    assert {k:(x,y) for n,k,x,y in changes if n.endswith("::invoice_96")} == {
        "steps":(11383,3393), "builtin.range_check_builtin":(2548,480),
        "holes":(284,190), "gas":(1328790,374690)}
    one = review_runtime.load("one", HERE)
    overall = review_runtime.load("overall_one", HERE)
    assert overall == review_runtime.load("overall_two", HERE)
    assert overall["machine"] == one["machine"]
    assert overall["revisions"]["A"] == review_runtime.load("../one")["revisions"]["A"]
    assert overall["revisions"]["B"] == one["revisions"]["B"]
    assert overall["samples"][1] == one["samples"][1]
    bench_products.bench.review(overall)
    combined = verify(overall)
    assert len({n for n,k,x,y in combined}) == 39
    assert len({n for n,k,x,y in combined if k == "steps" and x > y}) == 39
    assert len({n for n,k,x,y in combined if k == "gas" and x > y}) == 39
    assert [(n,k,x,y) for n,k,x,y in combined if y>x] == [("cases::cases::chains","holes",1,81)]
    assert {k:(x,y) for n,k,x,y in combined if n.endswith("::invoice_96")} == {
        "steps":(17784,3393), "builtin.range_check_builtin":(4511,480),
        "holes":(382,190), "gas":(2116120,374690)}


if __name__ == "__main__":
    main()
