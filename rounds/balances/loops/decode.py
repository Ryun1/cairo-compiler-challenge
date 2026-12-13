"""Extract both outgoing stack-copy paths from offset-annotated CASM."""
import re

WORD = 2**128


def decode(text, new):
    rows = {}
    for line in text.splitlines():
        if line.startswith("%{"):
            continue
        op, offset = line.rsplit("; // ",1)
        pc = int(offset)
        assert pc not in rows
        rows[pc] = op
    assert list(rows)[-1] == 438 and rows[438] == "ret"  # 439 words
    threshold = 3510 if new else 3910
    assert rows[285] == f"[ap + 0] = [fp + -9] + {WORD-threshold}, ap++"
    assert rows[290] == f"[fp + -9] = [ap + 0] + {threshold}, ap++"
    assert rows[345] == "jmp rel 7 if [ap + -1] != 0, ap++"
    assert rows[347] == f"[ap + -1] = [ap + 0] + {WORD}, ap++"
    assert rows[349] == "[ap + -1] = [[ap + -7] + 0]"
    assert rows[352] == "[ap + -1] = [[ap + -6] + 0]"
    check = 367 if new else 363
    assert rows[350] == f"jmp rel {check-350}"
    assert rows[check] == f"[fp + -3] = [ap + 0] + {WORD-1}, ap++"
    assert rows[check+2] == "jmp rel 20 if [ap + -1] != 0"
    assert rows[check+4] == f"call rel {434-(check+4)}"
    assert rows[434] == f"[ap + 0] = {int.from_bytes(b'u256_add Overflow','big')}, ap++"
    def outgoing(pc):
        result = []
        for _ in range(24):
            op = rows[pc]
            if op == "ap += 2":
                result.append(".pad 2")
                pc += 2
            elif op.startswith("jmp rel "):
                pc += int(op.removeprefix("jmp rel "))
            elif op.startswith("call rel "):
                dest = pc + int(op.removeprefix("call rel "))
                assert rows[pc+2] == "ret"
                result.append(f".tailcall {dest}")
                return "[" + ", ".join(result) + "]"
            else:
                m = re.fullmatch(r"\[ap \+ 0\] = \[([af]p) \+ -(\d+)\](?: \+ (\d+))?, ap\+\+",op)
                assert m, (pc,op)
                src, back, add = m.groups()
                result.append(f".{src} {back} {add or 0}")
                pc += 2 if add else 1
        raise ValueError("Unterminated path")
    name = "new" if new else "old"
    return "\n".join(f"def {name}{path} : List Op :=\n  {outgoing(pc)}"
                     for path,pc in (("Plain",353),("Carry",check+22)))


def records(folder):
    return "\n".join(decode((folder/(n+".casm")).read_text(),i)
                     for i,n in enumerate(("balances","tails"))) + "\n"
