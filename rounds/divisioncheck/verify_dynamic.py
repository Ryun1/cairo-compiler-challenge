"""Generate independent kernel checks on dynamic division windows."""

import argparse
import hashlib
import itertools
import json
import os
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from capture_class import HERE, PIN, WEIGHTED, read
from dynamic_window import (
    K,
    P,
    R,
    Ref,
    Window,
    algorithm,
    ap,
    from_row,
    require,
    text_hint,
)

LIBRARY = (
    "proof/Arithmetic.lean",
    "proof/Product.lean",
    "radix/Guarantee.lean",
    "radix/Verifier.lean",
    "validation/Translation.lean",
    "division/Division.lean",
)


def check_proof(root, path, names):
    env = dict(os.environ, LEAN_PATH=str(root))
    r = subprocess.run(
        [
            "lean",
            "-j1",
            "-DwarningAsError=true",
            "-R",
            path.parent,
            "-o",
            root / (path.stem + ".olean"),
            path,
        ],
        check=False,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    if r.returncode or "sorry" in r.stdout or "error:" in r.stdout:
        raise ValueError((r.stdout + r.stderr)[-3200:])
    labels = set()
    for line in r.stdout.splitlines():
        if m := re.fullmatch(r"'([^']+)' depends on axioms: \[([^\]]*)\]", line):
            require(
                set(m[2].split(", ")) <= {"propext", "Classical.choice", "Quot.sound"},
                "unapproved axioms",
            )
            labels.add(m[1])
        if m := re.fullmatch(r"'([^']+)' does not depend on any axioms", line):
            labels.add(m[1])
    require(names <= labels, "missing theorem output")


def certify(windows, negative=(), constants=(), *, stake=False):
    """Kernel check an iterable of Windows against the actual words."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        domain = root / "Domain.lean"
        domain.write_text("\n".join((HERE.parent / p).read_text() for p in LIBRARY))
        check_proof(root, domain, set())
        for name, labels in (
            ("Facts", {"all", "honest"}),
            ("Decode", {"interpret", "checks", "fresh"}),
            ("Typed", {"typed", "certify"}),
        ):
            check_proof(root, HERE / (name + ".lean"), {"Dynamic." + n for n in labels})
        if stake:
            check_proof(
                root,
                HERE / "Stake.lean",
                {"Dynamic.Stake." + n for n in ("split_exact", "stage_exact", "power")},
            )
        imports = ""
        if constants:
            ratios = HERE.parent / "ratiocheck"
            check_proof(
                root,
                HERE.parent / "regions/commission/Ratio.lean",
                {"Ratio.specification"},
            )
            check_proof(root, ratios / "Slots.lean", {"Slots.division"})
            check_proof(root, ratios / "Kernel.lean", {"Slots.Kernel.certify"})
            imports = "import Kernel\n"
        src = [
            imports
            + "import Typed\nopen Dynamic\nset_option maxRecDepth 4096\nset_option maxHeartbeats 1000000\n"
        ]
        labels = set()
        for i, w in enumerate(windows):
            name = f"window{i}"
            labels.add(name)
            src.append(f"""
def data{i} : Site := {w.lean()}
theorem {name} : Certified data{i} := certify _ (by decide +kernel)
#print axioms {name}
""")
        for i, w in enumerate(negative):
            name = f"reject{i}"
            labels.add(name)
            src.append(f"""
def bad{i} : Site := {w.lean()}
theorem {name} : bad{i}.valid = false := by decide +kernel
#print axioms {name}
""")
        for i, term in enumerate(constants):
            name = f"constant{i}"
            labels.add(name)
            src.append(f"""
def fixed{i} : Slots.Kernel.Window := {term}
theorem {name} : Slots.Kernel.Certified fixed{i} := Slots.Kernel.certify _ (by decide +kernel)
#print axioms {name}
""")
        path = root / "Sites.lean"
        path.write_text("".join(src))
        check_proof(root, path, labels)
        return hashlib.sha256(path.read_bytes()).hexdigest()


def standalone():
    # This ABI and the entry offset come from the independent wrapper
    # check. The arithmetic domain, output locations and RC pointers
    # below are reconstructed from source rather than extracted metadata.
    evidence = json.loads((WEIGHTED / "assembled.json").read_text())
    require(evidence["compilers"]["B"]["commit"] == PIN, "standalone revision")
    scales = {f"runtime_{w}": (2**w - 1, False) for w in (8, 16, 32, 64)}
    scales.update(
        {f"scale_{i}": (v, True) for i, v in enumerate([2, 7_500_000_000, K - 1])}
    )
    require(scales.keys() == evidence["programs"].keys(), "standalone cases")
    for name, (maximum, fixed) in scales.items():
        program = evidence["programs"][name]["B"]
        words = program["words"]
        ptr = Ref(True, -5 if fixed else -6)
        d = Ref(True, -3)
        args = [
            (173, 1, Ref(True, ptr.off + 1), R - 1, 1, K - 1),
            (182 + int(fixed), 4, ap(-1), (K - 2) * maximum, 1, K - 1),
            (237 + 3 * int(fixed), 1, ap(-1), (R - 1) * maximum, K, R - 1),
        ]
        entries = []
        for (loc, size), hint in zip(program["offsets"], program["hints"], strict=True):
            require(size == 1, "standalone hint multiplicity")
            if loc >= 151 and "divmod(" in hint and "memory[fp + -3]" in hint:
                entries.append(loc)
        require(entries == [a[0] for a in args], "standalone sites")
        for pc, i, x, xmax, low, high in args:
            k, _cap = algorithm(xmax, low, high)
            size = {5: 8, 6: 11, 7: 17}[k]
            j = i + (3 if k == 5 else 4)
            meta = tuple(
                text_hint(pos, h)
                for (pos, _), h in zip(
                    program["offsets"], program["hints"], strict=True
                )
                if pc <= pos < pc + size
            )
            types = ((0, xmax), (low, high), (0, xmax // low), (0, high - 1))
            yield Window(
                types,
                ptr,
                i,
                x,
                d,
                ptr,
                j,
                ap(-2),
                ap(-1),
                k,
                pc,
                meta,
                tuple(words[pc : pc + size]),
            ).check()


def staking():
    from bisect import bisect_right
    from collections import deque

    data = read()
    artifact = data["class"]
    words = [int(w, 16) for w in artifact["bytecode"]]
    hints = artifact["hints"]
    require(
        int(artifact["prime"], 16) == P and all(0 <= n < P for n in words),
        "class field",
    )
    require(all(h and 0 <= pos < len(words) for pos, h in hints), "hint slots")
    require(all(a[0] < b[0] for a, b in itertools.pairwise(hints)), "hint order")
    locations = data["functions"]
    lengths = artifact["bytecode_segment_lengths"]
    require(len(lengths) == len(locations), "segment count")
    start = 0
    starts = []
    for i, ((fid, stmt, pc), n) in enumerate(zip(locations, lengths, strict=True)):
        require(i == fid and n > 0 and pc == start, "segment boundaries")
        starts.append(stmt)
        start += n
    require(start == len(words) and starts == sorted(set(starts)), "segments")
    root = data["entry"]
    [external] = [
        v
        for v in artifact["entry_points_by_type"]["EXTERNAL"]
        if v["selector"] == data["selector"]
    ]
    require(external["offset"] == locations[root][2], "get_stakers offset")

    def owner(stmt, pc, end):
        i = bisect_right(starts, stmt) - 1
        begin = locations[i][2]
        require(
            i >= 0 and begin <= pc < end <= begin + lengths[i], "unmapped statement"
        )
        return i

    calls = {}
    prev = -1
    for s, pc, end, dest in data["calls"]:
        i = owner(s, pc, end)
        require(
            prev < pc and end == pc + 2 and words[pc] == 0x1104800180018000,
            "invalid call",
        )
        require(
            0 <= dest < len(locations)
            and (pc + words[pc + 1]) % P == locations[dest][2],
            "call offset",
        )
        calls.setdefault(i, []).append((dest, pc))
        prev = pc
    paths = {}
    pending = deque([(root, ())])
    while pending:
        i, path = pending.popleft()
        if i in paths:
            continue
        paths[i] = path
        for dest, pc in calls.get(i, ()):
            pending.append((dest, path + ((i, pc),)))
    dynamic = []
    constant = []
    prev = -1
    functions = set()
    for row in data["rows"]:
        s, pc, end = (row[k] for k in ("stmt", "pc", "end"))
        i = owner(s, pc, end)
        require(pc >= prev, "overlap")
        prev = end
        if row["refs"][2].isdecimal():
            require(i not in paths, "unexpected reachable constant")
            constant.append(constant_term(row, words, hints))
        else:
            require(i in paths, "orphaned dynamic division")
            functions.add(i)
            dynamic.append(from_row(row, words, hints))
    [owner_id] = functions
    require(len(dynamic) == 6 and len(constant) == 4, "class division sites")
    print(
        "call edges",
        len(data["calls"]),
        "reachable",
        len(paths),
        "path",
        paths[owner_id],
        "target",
        owner_id,
    )
    # Tie both triples to the expected amount, denominator, weight, and
    # the same input pointer on each scale's full-bytecode window.
    for (first, second, high), amount, weight in zip(
        (dynamic[:3], dynamic[3:]),
        (-6, -5),
        (7_500_000_000, 2_500_000_000),
        strict=True,
    ):
        require(
            first.x == Ref(True, amount) and first.d == Ref(True, amount + 2),
            "staking inputs",
        )
        require(
            second.x == high.x == ap(-1) and second.d == high.d == first.d,
            "staking dataflow",
        )
        require(
            (first.k, second.k, high.k) == (5, 5, 6)
            and (first.i, second.i, high.i) == (1, 4, 1),
            "staking layout",
        )
        require(
            first.types[:2] == ((0, R - 1), (0, K - 1))
            and second.types[:2] == ((0, (K - 2) * weight), (0, K - 1))
            and high.types[:2] == ((0, (R - 1) * weight), (K, R - 1)),
            "staking domains",
        )
        require(
            second.pc == first.pc + 10 and second.ptr == first.post.move(1),
            "staking adjacent division",
        )
        scale = 0x484480017FFF8000
        require(
            words[first.pc + 8 : second.pc] == [scale, weight]
            and words[second.pc + 8 : second.pc + 11]
            == [0x484480017FF88000, weight, 0x48307FFD7FFF8000],
            "low recombination",
        )
        require(
            words[high.pc - 2 : high.pc]
            == [0x4846800100008000 + ((32768 + amount) << 16), weight],
            "high multiplication",
        )
    return dynamic, constant


def constant_term(row, words, hints):
    from dynamic_window import deref, interval, pointer, reference, register

    ptr, x, d, post, q, r = row["refs"]
    base, i = pointer(ptr)
    end, j = pointer(post)
    n = reference(x)
    d = int(d)
    pc, stop = row["pc"], row["end"]
    [(loc, [record])] = [(loc, meta) for loc, meta in hints if pc <= loc < stop]
    require(set(record) == {"DivMod"} and loc == pc, "constant hint")
    h = record["DivMod"]
    require(
        set(h) == {"lhs", "rhs", "quotient", "remainder"}
        and set(h["rhs"]) == {"Immediate"}
        and int(h["rhs"]["Immediate"], 16) == d
        and deref(h["lhs"]) == n
        and register(h["quotient"]) == ap(0)
        and register(h["remainder"]) == ap(1),
        "constant arguments",
    )
    require(
        row["ap"] == 4
        and end == base.move(4)
        and j == i + 3
        and reference(q) == ap(-4)
        and reference(r) == ap(-3),
        "constant outputs",
    )
    (lo, hi), den, quo, rem = map(interval, row["types"])
    require(
        den == (d, d)
        and quo == (lo // d, hi // d)
        and rem == (0, d - 1)
        and quo[1] < R,
        "constant intervals",
    )
    term = ",".join(map(str, words[pc:stop]))
    return f"⟨{base.lean()},{i},{n.lean()},{d},{pc},⟨{pc},{n.lean()},{d},⟨false,0⟩,⟨false,1⟩⟩,[{term}]⟩"


def synthetic():
    """Additional register, extreme bound and root controls, separate from captures."""
    from dynamic_window import template

    cases = [
        (1, K - 1, R - 1),
        (K, R, (R - 1) * 32),
        (K, R, (R - 1) * (K - 1)),
    ]
    for lo, hi, m in cases:
        ptr, x, d = ap(-3), ap(-2), ap(-1)
        k, cap = algorithm(m, lo, hi)
        i = 32760
        delta = 3 if k == 5 else 4
        types = ((0, m), (lo, hi), (0, m // lo), (0, hi - 1))
        hints = [(777, x, d, ap(k - 2), ap(k - 1))]
        if k == 7:
            hints.append((783, ap(0), cap, ap(-3)))
        yield Window(
            types,
            ptr,
            i,
            x,
            d,
            ptr.move(k),
            i + delta,
            ap(-2),
            ap(-1),
            k,
            777,
            tuple(hints),
            template(ptr, i, x, d, k, cap),
        ).check()


def reject(windows):
    """Require negative controls to fail at the expected validation stage."""
    from dataclasses import replace

    cases = 0
    selected = []
    seen = set()
    for w in windows:
        for bad in w.mutations():
            try:
                bad.check()
            except ValueError:
                cases += 1
                continue
            raise RuntimeError("accepted altered window")
        if w.k not in seen:
            seen.add(w.k)
            # Kernel rejection on an instruction, hint, postcondition,
            # premature AP read, endpoint and a dropped cap test.
            selected.extend(
                [
                    replace(w, words=w.words[:-1] + (w.words[-1] ^ 1,)),
                    replace(w, hints=w.hints[:-1]),
                    replace(w, post=w.ptr.move(w.k + 1), j=w.j + 1),
                    replace(w, d=ap(1)),
                    replace(w, types=w.types[:2] + ((0, R), w.types[3])),
                ]
            )
            if w.k >= 6:
                selected.append(replace(w, words=w.words[:-3] + w.words[-2:]))
            if w.k == 7:
                selected.append(replace(w, words=w.words[:7] + (4,) + w.words[8:]))
    print("mutations rejected", cases, "kernel negatives requested", len(selected))
    return selected


def counterexamples():
    # If the fourth RC is omitted, q*d+r=x (mod P) admits a second
    # solution with 128-bit q,r. This is also a witness to why the
    # quotient or divisor limit must be enforced on *both* split arms.
    for d in (R - 1, R):
        q, r = divmod(P, d)
        require(
            0 < q < R and 0 <= r < d and 0 <= d - r - 1 < R and q * d + r == P,
            "counterexample",
        )
        require(q >= 2**96 and d >= 2**96, "would pass split")
    # At the overlap, d and q are both below the cap and either choice
    # should be admitted, including non-canonical true values such as P-1.
    for f in (0, 1, P - 1):
        d = K
        q, r = divmod(K + 1, d)
        selected = q if f else d
        require(selected + R - 2**96 < R and q * d + r == K + 1, "overlap")


def main():
    if not __debug__:
        raise RuntimeError("enable assertions")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--lean", action="store_true")
    args = cli.parse_args()
    counterexamples()
    direct = list(standalone())
    dynamic, constants = staking()
    for name, rows in [("standalone", direct), ("class", dynamic)]:
        print(
            name,
            dict(Counter(w.k for w in rows)),
            sum(len(w.words) for w in rows),
            "words",
            sum(len(w.hints) for w in rows),
            "hints",
        )
    extra = list(synthetic())
    print("synthetic (not emitted)", len(extra))
    windows = direct + dynamic + extra
    negative = reject(windows)
    if args.lean:
        digest = certify(windows, negative, constants, stake=True)
        print(
            "kernel accepted",
            len(windows),
            "dynamic",
            len(constants),
            "constant",
            len(negative),
            "rejections",
            digest,
        )


if __name__ == "__main__":
    main()
