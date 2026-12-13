"""Discharge per-use verification conditions from extracted Starknet class data."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
PROOFS = ("../proof/Arithmetic.lean", "../proof/Product.lean",
          "../radix/Guarantee.lean", "../radix/Verifier.lean", "Translation.lean")
KINDS = {"bounded_int_"+k:k for k in ("add","sub","mul")}
CELL = r"\[(ap|fp) \+ (-?[0-9]+)\]"
EXPR = re.compile(r"("+CELL+r") ([+*-]) ("+CELL+r"|[0-9]+)")


def nat(value):
    if type(value) is not int or value < 0:
        raise ValueError(f"Expected natural number, got {value!r}")
    return value


def bounds(ty):
    if ty == "felt252":
        return 0, 2**251 + 17*2**192
    if m := re.fullmatch(r"u(8|16|32|64|128)", ty):
        return 0, 2**int(m[1])-1
    if m := re.fullmatch(r"BoundedInt<([0-9]+), ([0-9]+)>",ty):
        return int(m[1]), int(m[2])
    raise ValueError(f"Unsupported arithmetic type {ty!r}")


def ref(text):
    if m := re.fullmatch(CELL,text):
        off = int(m[2])
        if -32768 <= off < 32768:
            return "⟨"+str(m[1]=="fp").lower()+","+str(off)+"⟩"
    raise ValueError(f"Invalid register {text!r}")


def arg(text):
    if re.fullmatch("[0-9]+",text):
        return ".imm "+str(int(text))
    return ".cell "+ref(text)


def expr(text):
    m = EXPR.fullmatch(text)
    if not m:
        raise ValueError(f"Unsupported expression {text!r}")
    op = {"+":"add","-":"sub","*":"mul"}[m[4]]
    return f"⟨.{op},{ref(m[1])},{arg(m[5])}⟩"


def term(row, use):
    _, lib, types, cells, _ = row
    a,b,out = map(bounds,types)
    x,y,produced = cells
    if y.isdecimal() and not b[0] <= int(y) <= b[1]:
        raise ValueError("Immediate outside its declared interval")
    intervals = ",".join(f"⟨{lo},{hi}⟩" for lo,hi in (a,b,out))
    _,delta,consumed,*tail = use
    store = "none"
    if tail:
        pc,dst,skip,words = tail
        nat(pc)
        if not all(re.fullmatch(r"[0-9]+",w) for w in words):
            raise ValueError("Invalid instruction words")
        store = f"some ⟨{ref(dst)},{nat(skip)},[{','.join(words)}]⟩"
    return (f"⟨⟨.{KINDS[lib]},{intervals}⟩,{ref(x)},{arg(y)},"
            f"{expr(produced)},{nat(delta)},{expr(consumed)},{store}⟩")


def obligations(data):
    counts = Counter()
    seen = set()
    for row in data["rows"]:
        i,op,_,_,uses = row
        if nat(i) in seen or not uses:
            raise ValueError("Repeated or unconsumed statement")
        seen.add(i)
        counts[op] += 1
        for use in uses:
            if nat(use[0]) <= i:
                raise ValueError("Invalid use order")
            yield term(row,use)
    if counts != {k:data["counts"].get(k,0) for k in KINDS if data["counts"].get(k,0)}:
        raise ValueError("Missing arithmetic statements")


def cast_term(row):
    idx,src,dst,a,b = row
    nat(idx)
    lo,hi = bounds(src)
    lower,upper = bounds(dst)
    if not all(re.fullmatch(r"[][a-z0-9 +*/-]+",t) for t in (a,b)):
        raise ValueError("Invalid cell expression")
    if a.isdecimal() and not lo <= int(a) <= hi:
        raise ValueError("Immediate outside source range")
    return f'widen ⟨{lo},{hi}⟩ ⟨{lower},{upper}⟩ "{a}" "{b}"'


def check(reports, negative=()):
    lines = [(HERE/n).read_text() for n in PROOFS]
    lines += ["namespace Checked.Translation", "set_option maxRecDepth 4096"]
    total = casts = 0
    for data in reports:
        seen = {row[0] for row in data["rows"]}
        if len(data["casts"]) != data["counts"].get("upcast",0):
            raise ValueError("Missing casts")
        for cast in data["casts"]:
            if cast[0] in seen:
                raise ValueError("Repeated statement")
            seen.add(cast[0])
            lines.append(f"example : {cast_term(cast)} = true := by decide +kernel")
            casts += 1
        for site in obligations(data):
            lines.append(f"example : Site.valid {site} = true := by decide +kernel")
            total += 1
    for condition in negative:
        lines.append(f"example : {condition} = false := by decide +kernel")
    lines.append("end Checked.Translation")
    if not total and not casts:
        raise ValueError("No bounded arithmetic to verify")
    content = "\n".join(lines)+"\n"
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/"Check.lean"
        path.write_text(content)
        run = subprocess.run(["lean","-j2","-M","2600","-DwarningAsError=true",path],
                             text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=300)
        if run.returncode or "sorryAx" in run.stdout or "_native" in run.stdout:
            raise ValueError(run.stdout[:2400])
        for name in ("sound","product","widen_sound"):
            if f"Translation.{name}' depends on axioms" not in run.stdout:
                raise ValueError("Missing theorem "+name)
    return dict(checked=total, casts=casts, negative=len(negative), proof=run.stdout,
                source=hashlib.sha256(content.encode()).hexdigest())


def extract(binary, path):
    result = subprocess.check_output([binary,path],timeout=120)
    return json.loads(result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("extractor",type=Path)
    p.add_argument("classes",type=Path,nargs="+")
    args = p.parse_args()
    reports = []
    for path in args.classes:
        data = extract(args.extractor.resolve(),path)
        print(path, data["hash"], len(data["rows"]), "operations",flush=True)
        reports.append(data)
    print(check(reports))
