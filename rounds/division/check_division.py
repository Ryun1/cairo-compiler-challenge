"""Verify exactly the constant bounded divrem form and screen adjacent chains."""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"validation"))
from validate import CELL, PROOFS, bounds, extract, nat, ref

SOURCES = tuple("../validation/"+s for s in PROOFS) + ("Division.lean","Chains.lean")


def pointer(text):
    m = re.fullmatch("("+CELL+r")(?: \+ ([0-9]+))?",text)
    if not m:
        raise ValueError("Unsupported builtin pointer "+text)
    return f"{ref(m[1])},{int(m[4] or 0)}"


def reg(cell):
    if set(cell) != {"register","offset"} or type(cell["offset"]) is not int:
        raise ValueError("Malformed hint operand")
    if cell["register"] not in ("AP","FP"):
        raise ValueError("Expected AP or FP")
    return ref(f"[{cell['register'].lower()} + {cell['offset']}]")


def hint(hints):
    [(pc,[record])] = hints
    if set(record) != {"DivMod"}:
        raise ValueError("Expected divmod hint")
    args = record["DivMod"]
    if (set(args) != {"lhs","rhs","quotient","remainder"} or
        set(args["lhs"]) != {"Deref"} or set(args["rhs"]) != {"Immediate"}):
        raise ValueError("Unsupported hint shape")
    x = reg(args["lhs"]["Deref"])
    d = nat(int(args["rhs"]["Immediate"],16))
    return f"⟨{nat(pc)},{x},{d},{reg(args['quotient'])},{reg(args['remainder'])}⟩"


def term(row):
    ptr,x,d,post,q,r = row["cells"]
    if not d.isdecimal() or len(row["types"])!=4:
        raise ValueError("Expected constant divisor and four arithmetic types")
    types = ",".join(f"⟨{a},{b}⟩" for a,b in map(bounds,row["types"]))
    words = [str(nat(int(w))) for w in row["words"]]
    return (f"⟨⟨{types},{int(d)}⟩,{pointer(ptr)},{ref(x)},{pointer(post)},{ref(q)},"
            f"{ref(r)},{nat(row['ap'])},{nat(row['pc'])},{hint(row['hints'])},[{','.join(words)}]⟩")


def chains(rows):
    groups = []
    end = index = -1
    for b in rows:
        if nat(b["i"])<=index or nat(b["pc"])<end:
            raise ValueError("Repeated or overlapping arithmetic")
        index,end = b["i"],b["pc"]+len(b["words"])
        a = groups[-1][-1] if groups else None
        if (a and b["straight"] is True and b["cells"][1] in a["cells"][4:]
                and a["cells"][3]==b["cells"][0]):
            groups[-1].append(b)
        else:
            groups.append([b])
    return groups


def mutants(row):
    # Mutate each of 64 bits in each actual instruction word. Also
    # change the two immediates separately, including the shift.
    for index in (0,1,3,4,5,7):
        for bit in range(64):
            bad = deepcopy(row)
            bad["words"][index] = str(int(bad["words"][index]) ^ (1<<bit))
            yield bad
    for index in (2,6):
        bad = deepcopy(row)
        bad["words"][index] = str(int(bad["words"][index])+1)
        yield bad
    for key, values in (("types",["u8"]*4), ("cells",["[fp + -99]","[fp + -99]","3",
                                                     "[fp + -99]","[ap + -3]","[ap + -4]"])):
        for i,value in enumerate(values):
            bad = deepcopy(row)
            bad[key][i] = value
            yield bad
    for key in ("pc","ap"):
        bad = deepcopy(row)
        bad[key] += 1
        yield bad
    for key in ("lhs","rhs","quotient","remainder"):
        bad = deepcopy(row)
        arg = bad["hints"][0][1][0]["DivMod"][key]
        if key=="rhs":
            arg["Immediate"]="0x3"
        elif key=="lhs":
            arg["Deref"]["offset"]+=1
        else:
            arg["offset"]+=1
        yield bad


def check(reports, negative=False):
    lines = [(HERE/n).read_text() for n in SOURCES]
    lines += ["namespace Checked.DivMod", "set_option maxRecDepth 4096"]
    stats = []
    sample = None
    for n,data in enumerate(reports):
        count = Counter()
        for group in chains(data["rows"]):
            count[f"length_{len(group)}"] += 1
            parts = []
            for row in group:
                name = f"site{n}_{row['i']}"
                lines.append(f"def {name} : Site := {term(row)}")
                lines.append(f"example : Site.valid {name} = true := by decide +kernel")
                parts.append(name)
                count["sites"] += 1
                if sample is None:
                    sample = row
            if len(group)<2:
                continue
            for j,(a,b) in enumerate(zip(group,group[1:])):
                q = a["cells"][4]==b["cells"][1]
                count["quotient" if q else "remainder"] += 1
                link = f"linked {parts[j]} {parts[j+1]}"
                lines.append(f"example : {link} {str(q).lower()} = true := by decide +kernel")
                if negative:
                    lines.append(f"example : {link} {str(not q).lower()} = false := by decide +kernel")
            ds = ",".join(p+".info.d" for p in parts)
            lines.append(f"example : safe [{ds}] = true := by decide +kernel")
        stats.append(dict(count))
    if sample is None:
        raise ValueError("No bounded division to verify")
    bad = []
    if negative:
        bad = [term(r) for r in mutants(sample)]
        if len(set(bad))!=402:
            raise ValueError("Expected 402 distinct corruptions")
        lines += [f"example : Site.valid {t} = false := by decide +kernel" for t in bad]
        lines.append("example : safe [2^64,2^64] = false := by decide +kernel")
    lines.append("end Checked.DivMod")
    content = "\n".join(lines)+"\n"
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/"Check.lean"
        path.write_text(content)
        run = subprocess.run(["lean","-j2","-M","2800","-DwarningAsError=true",path],
                             text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=300)
        if run.returncode or "sorryAx" in run.stdout or "_native" in run.stdout:
            raise ValueError(run.stdout[:3200])
        for name in ("unique","sound","full_step","equivalent","transport","cost"):
            if f"DivMod.{name}' depends on axioms" not in run.stdout:
                raise ValueError("Missing proof "+name)
    return dict(stats=stats, mutations=len(bad), proof=run.stdout,
                source=hashlib.sha256(content.encode()).hexdigest())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("extractor",type=Path)
    p.add_argument("classes",type=Path,nargs="+")
    args = p.parse_args()
    reports = [extract(args.extractor.resolve(),path) for path in args.classes]
    for path,report in zip(args.classes,reports):
        print(path,report["hash"],len(report["rows"]),"bounded divisions",flush=True)
    print(check(reports)["stats"])
