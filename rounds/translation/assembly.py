"""Independent assembly of the retained straight-line Stone instruction subset."""
import re

from sierra import require, shape

REF = r"\[(ap|fp) \+ (-?\d+)\]"


def operand(text):
    m = re.fullmatch(REF, text)
    require(m, "operand " + text)
    return int(m[1] == "fp"), int(m[2])


def instruction(a, b, c, flags):
    fields = (a, b, c)
    require(all(-32768 <= off < 32768 for off in fields), "offset")
    return (flags << 48) + sum((off + 32768) << (16*i) for i, off in enumerate(fields))


def assemble(line):
    if line == "ret;":
        return [instruction(-2, -1, -1, 2**13 + 2**7 + 8 + 2 + 1)]
    m = re.fullmatch(r"(.+?) = (.+?)(, ap\+\+)?;", line)
    require(m, "instruction " + line)
    dst_fp, dst = operand(m[1])
    flags = 2**14 + 2**11*int(bool(m[3])) + dst_fp
    expr = m[2]
    indirect = re.fullmatch(rf"\[{REF} \+ (-?\d+)\]", expr)
    if indirect:
        base_fp = int(indirect[1] == "fp")
        return [instruction(dst, int(indirect[2]), int(indirect[3]), flags + 2*base_fp)]
    arithmetic = re.fullmatch(r"(\[.+?\]) ([+*]) (.+)", expr)
    if arithmetic:
        base_fp, a = operand(arithmetic[1])
        flags += 32 if arithmetic[2] == "+" else 64
        rhs = arithmetic[3]
    else:
        base_fp, a, rhs = 1, -1, expr
    flags += base_fp*2
    if re.fullmatch(r"\d+", rhs):
        return [instruction(dst, a, 1, flags+4), int(rhs)]
    rhs_fp, b = operand(rhs)
    return [instruction(dst, a, b, flags+(8 if rhs_fp else 16))]


def check(text, words, name, shared):
    family, _, d = shape(name)
    runtime = family == "runtime"
    q = 3 if runtime else 0
    x = -4 if runtime else -3
    y = "memory[fp + -3]" if runtime else str(d)
    hint = (f"%{{ (memory[ap + {q}], memory[ap + {q+1}]) = "
            f"divmod(memory[fp + {x}], {y}) %}}")
    result, pcs = [], []
    for line in text.splitlines():
        if line.startswith("%{"):
            require(line == hint, "hint text")
            pcs.append(len(result))
        else:
            result.extend(assemble(line))
    require(pcs == ([] if family == "bits" else [0] if shared else [0, 8]), "hint PCs")
    require(result == words, "assembly and bytecode disagree")
