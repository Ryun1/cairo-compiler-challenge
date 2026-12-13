"""Translate actual debug bindings and malformed word sequences into Lean inputs."""
import re

CELL = r"\[(ap|fp) \+ (-?\d+)\]"
REGISTER = r"CellRef \{ register: (AP|FP), offset: (-?\d+) \}"
HINTS = re.compile(
    r"\[\((\d+), \[Core\(Core\(DivMod \{ lhs: Deref\(" + REGISTER +
    r"\), rhs: Deref\(" + REGISTER + r"\), quotient: " + REGISTER +
    r", remainder: " + REGISTER + r" \}\)\)\]\), "
    r"\((\d+), \[Core\(Core\(TestLessThan \{ lhs: Deref\(" + REGISTER +
    r"\), rhs: Immediate\(BigIntAsHex \{ value: (\d+) \}\), dst: " + REGISTER +
    r" \}\)\)\]\)\]")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def cell(text):
    m = re.fullmatch(CELL, text)
    require(m, "unexpected reference " + text)
    return m[1], int(m[2])


def pointer(text):
    m = re.fullmatch(CELL + r"(?: \+ (\d+))?", text)
    require(m, "unexpected pointer " + text)
    return (m[1], int(m[2])), int(m[3] or 0)


def ref(value):
    kind, off = value
    return f"{kind.lower()} ({off})"


def hint_term(text):
    match = HINTS.fullmatch(text)
    require(match, "malformed pair of hint records")
    def arg(i):
        return ref((match[i], int(match[i+1])))
    return ("⟨" + ",".join([match[1],arg(2),arg(4),arg(6),arg(8),match[10],
                           arg(11),match[13],arg(14)]) + "⟩")


def check_program(program):
    """The call inventory is independent of the extractor's filter."""
    sierra = program["sierra"]
    declarations = re.findall(r"^libfunc (\[\d+\]) = u128_safe_divmod;$", sierra, re.M)
    require(len(declarations) <= 1, "unexpected libfunc IDs")
    statements = re.findall(r"^(?:\[\d+\]|return)\(.+", sierra, re.M)
    indices = [idx for idx, line in enumerate(statements)
               if declarations and line.startswith(declarations[0] + "(")]
    require(indices == [s["stmt"] for s in program["sites"]], "Sierra coverage mismatch")
    require(isinstance(program["words"], list) and all(type(w) is int for w in program["words"]),
            "unexpected bytecode")
    last = 0
    for s in program["sites"]:
        require(s["end"] == s["start"] + 17 and s["start"] >= last and
                s["end"] <= len(program["words"]), "unexpected bytecode interval")
        last = s["end"]
        require(s["hints"][1:-1] in program["hints"], "incomplete hint record")
        require(s["delta"] == "Known(7)", "unexpected AP change")
        require(len(s["cells"]) == 6, "wrong arity")
    return [(s, program["words"][s["start"]:s["end"]]) for s in program["sites"]]


def term(site, words):
    address, x, d, result, q, r = site["cells"]
    ptr, idx = pointer(address)
    out, end = pointer(result)
    require(all(0 <= v < 2**251 + 17*2**192 + 1 for v in words), "unexpected field value")
    args = [ref(ptr), ref(cell(x)), ref(cell(d)), str(idx), ref(out), str(end),
            ref(cell(q)), ref(cell(r)), "7", str(site["start"]), hint_term(site["hints"]), str(words)]
    return "⟨" + ",".join(args) + "⟩"


def source(label, site, words, exhaust):
    lines = [
        f"def {label} : Site128 := {term(site,words)}",
        f"theorem certified_{label} : Certified {label} := certify {label} (by decide +kernel)",
        f"#print axioms certified_{label}",
    ]
    # Exercise every instruction and immediate. On the direct example,
    # flip all 64 bits of each opcode word and 128 of the shift literals.
    count = 0
    for i in range(len(words)):
        if not exhaust:
            bits = (0,63)
        elif i in (9,13):
            bits = range(128)
        else:
            bits = range(64)
        for bit in bits:
            mutated = words.copy()
            mutated[i] ^= 1 << bit
            lines.append(f"example : ({{ {label} with words := {mutated} }} : Site128).valid = false"
                         " := by decide +kernel")
            count += 1
    for change in [
        "delta := 6", "outIdx := " + label + ".idx+3", "q := ap (-1)", "r := ap (-2)",
        "x := ap 0", "words := " + label + ".words.drop 1",
        "words := " + label + ".words ++ [0]",
        "hints := { " + label + ".hints with rhs := root-1 }",
        "hints := { " + label + ".hints with flag := ap (-2) }",
        "hints := { " + label + ".hints with comparePC := " + label + ".pc+5 }",
    ]:
        lines.append(f"example : ({{ {label} with {change} }} : Site128).valid = false"
                     " := by decide +kernel")
        count += 1
    return lines, count
