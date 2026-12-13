"""Compare an ordinary signed result with endpoint trimming and exact wrapping."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "translation"))
import capture

TEMP = capture.WORK / "endpointcheckrun"
TREE = capture.WORK / "linearmul"
PIN = "27cd1388fe36bc689ceba77055f3859bc0f631bc"
SNAP = HERE / "receipts.json"


def cases():
    for k in (8, 16, 32, 64, 128):
        for family in ("dot", "inc", "dec", "plus_negative", "minus_negative"):
            if k == 8 and family == "dot":
                continue
            yield family, k


def program(kind, k, trim):
    n = 1 << (k // 2 - 1)
    h = 1 << (k - 1)
    dot = kind == "dot"
    op = "sub" if kind in ("dec", "minus_negative") else "add"
    upper = kind in ("inc", "minus_negative", "dot")
    status = "Above" if upper else "Below"
    sign = "max" if upper else "min"
    wrapped = -h if upper else h - 1
    other = "0, 1" if kind in ("inc", "dec") else "-1, 0"
    lo, hi = (-h + 2 * n, h) if dot else ((-h, h) if upper else (-h - 1, h - 1))
    types = ["Wide = i" + str(k), "Tag = u8", "Zero = Const<Tag, 0>"]
    funcs = [
        "align = branch_align",
        "tag = store_temp<Tag>",
        "save = store_temp<Wide>",
        "zero = const_as_immediate<Zero>",
    ]
    body = []
    if dot:
        types += [f"Small = i{k // 2}", f"Product = BoundedInt<{-n * n + n}, {n * n}>"]
        funcs += ["mul = bounded_int_mul<Small, Small>", "keep = store_temp<Product>"]
        body += [
            "mul(x, y) -> (p);",
            "keep(p) -> (p);",
            "mul(u, v) -> (q);",
            "keep(q) -> (q);",
        ]
        args = "x: Small, y: Small, u: Small, v: Small"
        operands = "Product, Product"
        lift = "Product"
    else:
        types += [f"Bit = BoundedInt<{other}>"]
        args = "p: Wide, q: Bit"
        operands = "Wide, Bit"
        lift = "Bit"

    def finish(t):
        body.extend(["align() -> ();", f"{t}() -> (status);"])
        if not trim:
            body.append("bump(rc) -> (rc);")
        body.append("tag(status) -> (status);")
        if trim:
            body.append("wrapped() -> (z);" if t != "zero" else "up(z) -> (z);")
        body.extend(
            [
                "save(z) -> (z);",
                "return(status, z);" if trim else "return(rc, status, z);",
            ]
        )

    if trim:
        types += [
            f"Sum = BoundedInt<{lo}, {hi}>",
            f"Good = BoundedInt<{lo + int(not upper)}, {hi - int(upper)}>",
            f"Wrapped = Const<Wide, {wrapped}>",
            f"{status} = Const<Tag, {2 if upper else 1}>",
        ]
        funcs += [
            f"combine = bounded_int_{op}<{operands}>",
            "flush = store_temp<Sum>",
            f"trim = bounded_int_trim_{sign}<Sum>",
            "wrapped = const_as_immediate<Wrapped>",
            f"{status.lower()} = const_as_immediate<{status}>",
            "up = upcast<Good, Wide>",
        ]
        body += [
            "combine(p, q) -> (z);",
            "flush(z) -> (z);",
            "trim(z) { fallthrough() good(z) };",
        ]
        finish(status.lower())
        body.append("good:")
        finish("zero")
    else:
        types += ["RC = RangeCheck", "Below = Const<Tag, 1>", "Above = Const<Tag, 2>"]
        funcs += [
            f"up = upcast<{lift}, Wide>",
            f"combine = i{k}_overflowing_{op}_impl",
            "below = const_as_immediate<Below>",
            "above = const_as_immediate<Above>",
            "bump = store_temp<RC>",
        ]
        if dot:
            body.append("up(p) -> (p);")
        body += [
            "up(q) -> (q);",
            "combine(rc, p, q) { fallthrough(rc, z) low(rc, z) high(rc, z) };",
        ]
        finish("zero")
        body.append("low:")
        finish("below")
        body.append("high:")
        finish("above")
    rc = "" if trim else "rc: RC, "
    ret = "" if trim else "RC, "
    return "\n".join(
        [f"type {s};" for s in types]
        + [""]
        + [f"libfunc {s};" for s in funcs]
        + [""]
        + body
        + ["", f"direct@0({rc}{args}) -> ({ret}Tag, Wide);", ""]
    )


def build():
    TEMP.mkdir(exist_ok=True)
    cli = TREE / "target/release/sierra-compile"
    if capture.revision(TREE)["commit"] != PIN:
        raise ValueError("compiler drift")
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        root = Path(tmp)
        old = capture.HERE
        try:
            capture.HERE = HERE.parent / "signedparamscheck"
            libs = capture.link(TREE, root / "driver")
        finally:
            capture.HERE = old
        data = {
            "revision": PIN,
            "libs": libs,
            "machine": capture.host(),
            "cli": capture.digest(cli),
            "images": {},
            "order": "ABBA",
        }
        si, ca = root / "p.sierra", root / "p.casm"
        for arm in "ABBA":
            group = {}
            for kind, k in cases():
                source = program(kind, k, arm == "B")
                si.write_text(source)
                subprocess.run([cli, si, ca], env=capture.ENV, cwd=TREE, check=True)
                out = subprocess.check_output(
                    [root / "driver", si], text=True, env=capture.ENV, cwd=TREE
                )
                entries, words, hints, casm = out.split("\n", 3)
                if casm != ca.read_text():
                    raise ValueError("assembler mismatch")
                group[f"{kind}_{k}"] = {
                    "source": source,
                    "words": json.loads(words),
                    "hints": hints,
                    "casm": casm,
                    "entries": json.loads(entries),
                }
            if data["images"].setdefault(arm, group) != group:
                raise ValueError("unstable image")
            print(arm, len(group), flush=True)
        if (
            capture.digest(cli) != data["cli"]
            or capture.revision(TREE)["commit"] != PIN
        ):
            raise ValueError("changed compiler")
        return data


if __name__ == "__main__":
    d = build()
    with SNAP.open("x") as fp:
        json.dump(d, fp, sort_keys=True, indent=1)
        fp.write("\n")
