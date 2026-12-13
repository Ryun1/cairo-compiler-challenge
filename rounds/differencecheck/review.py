"""Validate actual ABI declarations, CASM, hint structures and negative controls."""

import argparse
import json
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from debit_cases import differential
from evaluate import MESSAGE, A, Debit, Image, Invalid, P, W, require
from examples import examples
from record import HERE, NEW, PRIOR, TEMP, capture, inputs, report, sources

RECEIPT = HERE / "programs.json"
RETURN = (
    "Enum<ut@core::panics::PanicResult::<(core::integer::u256,)>, "
    "Struct<ut@Tuple, Struct<ut@core::integer::u256, u128, u128>>, "
    "Struct<ut@Tuple, Struct<ut@core::panics::Panic>, Array<felt252>>>"
)


def abi(text, ex):
    table = {}
    for line in text.splitlines():
        if line.startswith("type "):
            key, typ = re.fullmatch(
                r"type \[(\d+)\] = (.+?) \[storable: .*\];", line
            ).groups()
            require(key not in table, "type redefinition")
            table[key] = typ

    def expand(key):
        return re.sub(r"\[(\d+)\]", lambda m: expand(m[1]), table[key])

    [args] = re.findall(
        r"^\[\d+\]@F0\((.*?)\) -> \(\[(\d+)\], \[(\d+)\]\);$", text, re.MULTILINE
    )
    lhs, rc, result = args
    slots = re.findall(r"\[(\d+)\]: \[(\d+)\]", lhs)
    require(
        lhs == ", ".join(f"[{i}]: [{ty}]" for i, (_, ty) in enumerate(slots)),
        "parameter order",
    )
    require(
        [expand(ty) for _, ty in slots]
        == ["RangeCheck", *(f"u{w}" for w in ex.widths)],
        "parameter types",
    )
    require(slots[0][1] == rc and expand(result) == RETURN, "result shape")


def check_hints(image, n):
    def ap(i):
        return ("cell", "AP", i)

    expected = {
        n: ("TestLessThan", ("read", ap(-1)), ("imm", W), ap(0)),
        n + 2: ("DivMod", ("read", ap(-2)), ("imm", W), ap(3), ap(4)),
        n + 47: ("AllocSegment", ap(0)),
    }
    require(image.hints == expected, "changed hint")


class Alias(Debit):
    """Try to represent zero as P via q=A, r=1 after selecting failure."""

    def hint(self, spec):
        if spec[0] != "DivMod":
            return super().hint(spec)
        x, y, quot, rem = (self.expression(e) for e in spec[1:])
        require(x == 0 and y == W and A * y + 1 == P, "alias precondition")
        self.put(quot, A)
        self.put(rem, 1)


def reject(run, why):
    try:
        run()
    except Invalid as err:
        require(str(err) == why, "unrelated rejection")
        return
    raise ValueError("mutation survived")


def mutate(raw, ex):
    n = len(ex.charges)
    zero = [0] * len(ex.widths)
    good = Image(raw)
    check_hints(good, n)

    def edit(i, delta):
        words = good.words.copy()
        words[i] += delta
        return Image(dict(raw, words=words))

    def fake(p):
        return Alias(p, zero, n, fault=(0, "flip")).run()

    reject(lambda: fake(good), "failed RC")
    # This is a meaningful check. A one-unit relaxation at the equality
    # boundary actually admits the wrong panic for otherwise valid zero.
    require(good.words[n + 12] == W - 1, "unexpected special RC")
    require(
        fake(edit(n + 12, -1)) == (None, (A, 1, W - 1)),
        "missing boundary counterexample",
    )
    # Redirect a real parameter to its predecessor. Repetition must keep
    # multiplicity even when a single SSA value is reused 256 times.
    values = [0] * len(ex.widths)
    values[0] = 2 * n
    values[ex.charges[0]] = 1
    changed = edit(0, -(1 << 32))
    require(
        Debit(changed, values, n).run() != Debit(good, values, n).run(),
        "lost operand mutation",
    )
    # Change the propagated high half independently of the low result.
    require(good.words[n + 31] == 0, "unexpected high limb")
    reject(lambda: Debit(edit(n + 31, 1), zero, n).run(), "wrong u256 encoding")
    bad = [0, *([1] * (len(zero) - 1))]
    require(good.words[n + 43] == MESSAGE, "unexpected literal")
    reject(lambda: Debit(edit(n + 43, 1), bad, n).run(), "panic payload")
    # The checks and the returned RC pointer must match on both exits.
    reject(lambda: Debit(edit(n + 26, 1), zero, n).run(), "return frame")
    reject(lambda: Debit(edit(n + 36, -1), bad, n).run(), "return frame")
    text = raw["hints"].replace("offset: -2", "offset: -3", 1)
    reject(lambda: check_hints(Image(dict(raw, hints=text)), n), "changed hint")
    return 7


def prove(programs):
    code = [
        (HERE.parent / "sumproof/Casts.lean").read_text(),
        (HERE / "Encoding.lean").read_text(),
        "open Checked.Difference",
    ]
    for name, ex in examples().items():
        if ex.control:
            continue
        words = programs[name]["words"]
        code.append(
            f"theorem image_{name} : words {len(ex.widths)} {list(ex.charges)} = {words} := by decide +kernel"
        )
        code.append(f"#print axioms image_{name}")
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        path = Path(tmp) / "Images.lean"
        path.write_text("\n".join(code))
        check = subprocess.run(
            ["lean", "-M2600", "-j2", "-DwarningAsError=true", path],
            text=True,
            capture_output=True,
            check=False,
            timeout=120,
        )
        require(check.returncode == 0, check.stdout[-1200:] + check.stderr[-1000:])
        require(
            "sorryAx" not in check.stdout
            and "Checked.Difference.exact_trace" in check.stdout,
            "missing theorem",
        )
        for line in check.stdout.splitlines():
            m = re.fullmatch(r"'.*' depends on axioms: \[(.*)\]", line)
            require(
                m
                and set(m[1].split(", "))
                <= {"Classical.choice", "propext", "Quot.sound"},
                "unexpected axiom",
            )
        for name, ex in examples().items():
            if not ex.control:
                require(f"'image_{name}'" in check.stdout, "missing image proof")


def review(data):
    require(data["inputs"] == inputs() and data["sources"] == sources(), "source drift")
    require(
        [data["revisions"][a]["commit"] for a in "AB"] == [PRIOR, NEW], "tool drift"
    )
    left, right = (data["programs"][a] for a in "AB")
    require(left.keys() == right.keys() == examples().keys(), "coverage")
    require(
        data["samples"] == [report(a, data["programs"][a]) for a in "ABBA"],
        "edited receipt",
    )
    stats = Counter()
    for name, ex in examples().items():
        a, b = left[name], right[name]
        for p in (a, b):
            abi(p["sierra"], ex)
        counts = differential(ex, a, b)
        if ex.control:
            require(a == b, "control changed")
            stats["control_pairs"] += counts["pairs"]
        else:
            stats.update(counts)
            stats["mutations"] += mutate(b, ex)
            stats["words_before"] += len(a["words"])
            stats["words_after"] += len(b["words"])
    prove(right)
    return dict(sorted(stats.items()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    TEMP.mkdir(parents=True, exist_ok=True)
    data = json.loads(RECEIPT.read_text())
    print(review(data), flush=True)
    if args.rebuild:
        fresh = capture()
        for key in ("samples", "programs", "sources", "inputs"):
            require(data[key] == fresh[key], "changed " + key)


if __name__ == "__main__":
    main()
