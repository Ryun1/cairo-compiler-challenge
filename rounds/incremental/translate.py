"""Generate scalar Cairo and a matched mathematical specification. Check emitted assembly."""
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
ARG = r"(?:0|\[(?:fp|ap) \+ -[1-9][0-9]*\])"
PUSH = re.compile(r"\[ap \+ 0\] = (" + ARG + r")(?: ([+*]) (" + ARG + r"))?, ap\+\+;")


def operand(text):
    if text.startswith("[ap"):
        return f"(.back {int(text[7:-1]) - 1})"
    return {"[fp + -5]": ".word", "[fp + -4]": ".x", "[fp + -3]": ".y", "0": ".zero"}[text]


def decode(line):
    if line == "ret;":
        return ".ret"
    match = PUSH.fullmatch(line)
    if not match:
        raise ValueError(f"Unmodelled CASM: {line}")
    a, op, b = match.groups()
    if not op:
        return ".copy " + operand(a)
    name = {"+": ".plus", "*": ".times"}[op]
    return f".bin {name} {operand(a)} {operand(b)}"


def theorem(index, src, dst, operations, lines):
    code = ", ".join(map(decode, lines))
    expr = f"((x.val {operations[0]} y.val) % VerifiedScalar.prime)"
    for op in operations[1:]:
        expr = f"(({expr} {op} {expr}) % VerifiedScalar.prime)"
    return f"""
def program{index} : List Instr := [{code}]
example : program{index}.map render = {json.dumps(lines)} := by decide
theorem emitted{index} (w : Fin (2^{src})) (x y : Fin VerifiedScalar.prime) :
    returns w x y program{index} =
      (if w.val ≥ 2^{dst} then none else some [{expr}, w.val, 0]) := by
  have fits : ¬(w.val ≥ 2^{dst}) := by omega
  rw [ite_eq_right fits]
  rfl
#print axioms emitted{index}
"""


def source(src, dst, operations):
    expr = f"(x {operations[0]} y)"
    for op in operations[1:]:
        expr = f"({expr} {op} {expr})"
    return f"""pub fn probe(word: u{src}, x: felt252, y: felt252) -> (u{dst}, felt252) {{
    let wide: u128 = word.into();
    let narrowed: u{dst} = wide.try_into().unwrap();
    (narrowed, {expr})
}}
"""


def validate(tools, tmp, run):
    widths = (8, 16, 32, 64)
    cases = [(a, b, "*+") for a in widths for b in widths if a <= b]
    cases.extend((16, 32, ops) for ops in ("++", "+*", "**", "*+*", "+*+"))
    records = []
    proofs = []
    cairo, sierra, casm = [tmp / ("generated." + ext) for ext in ("cairo", "sierra", "casm")]
    for i, (src, dst, ops) in enumerate(cases):
        cairo.write_text(source(src, dst, ops))
        run(tools["cairo-compile"], "-s", cairo, sierra)
        run(tools["sierra-compile"], sierra, casm)
        lines = casm.read_text().splitlines()
        if len(lines) != len(ops) + 3:
            raise ValueError("Expected one push per shared level, tag, word and ret")
        proofs.append(theorem(i, src, dst, ops, lines))
        records.append(dict(source=cairo.read_text(), instructions=lines))
    prelude = (HERE / "Optimizer.lean").read_text() + "\nopen ScalarCASM\n"

    def check(body):
        path = tmp / "Translated.lean"
        path.write_text(prelude + body)
        return run("lean", "-DwarningAsError=true", path)

    try:
        axioms = check("".join(proofs))
    except subprocess.CalledProcessError as e:
        raise ValueError(e.output[:3000]) from e
    if "sorryAx" in axioms or axioms.count("'emitted") != len(cases):
        raise ValueError("Unproved obligations")

    original = records[0]["instructions"]
    mutations = {
        "missing_return": original[:-1],
        "wrong_operand": [line.replace("[ap + -3]", "[ap + -2]") for line in original],
        "wrong_operator": [line.replace(" * ", " + ") for line in original],
    }
    for name, lines in mutations.items():
        # All three parse and round-trip. Require the semantic goal to fail.
        try:
            check(theorem(0, *cases[0], lines))
        except subprocess.CalledProcessError as error:
            if "rfl" not in error.output or "error" not in error.output:
                raise ValueError(error.output[:1000]) from error
        else:
            raise ValueError(f"Accepted {name}")
    return {"programs": records, "axioms": axioms, "mutations_rejected": list(mutations)}
