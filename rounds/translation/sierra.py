"""Symbolic linear-value replay of the closed, branch-free Sierra test fragment."""
from functools import lru_cache
import re

ID = r"\[\d+\]"


def require(cond, where):
    if not cond:
        raise ValueError("Unexpected Sierra " + where)


def shape(name):
    family, n, *rest = name.split("_")
    if family == "fixed":
        [divisor] = rest
        return family, int(n), int(divisor)
    require(not rest and family in ("runtime", "bits"), name)
    return family, int(n), None


def variables(text):
    items = text.split(", ") if text else []
    require(all(re.fullmatch(ID, item) for item in items), text)
    return items


def replay(text, name, shared):
    family, width, d = shape(name)
    t = f"u{width}"
    is_bits = family == "bits"
    builtin = "Bitwise" if is_bits else "RangeCheck"
    outputs = ("and", "xor", "or") if is_bits else ("q", "r")
    tuple_ty = "Struct<ut@Tuple, " + ", ".join([t] * len(outputs)) + ">"
    result_ty, returned = tuple_ty, outputs
    inputs = [(builtin, 0), (t, "x")]
    if family == "fixed":
        scalar = f"BoundedInt<{d}, {d}>"
        nz = f"NonZero<{scalar}>"
        constant = f"Const<{nz}, Const<{scalar}, {d}>>"
        qtype = f"BoundedInt<0, {(2**width-1)//d}>"
        rtype = f"BoundedInt<0, {d-1}>"
        body = f"Struct<ut@Tuple, {tuple_ty}>"
        failure = "Struct<ut@Tuple, Struct<ut@core::panics::Panic>, Array<felt252>>"
        result_ty = (f"Enum<ut@core::panics::PanicResult::<((core::integer::{t}, "
                     f"core::integer::{t}),)>, {body}, {failure}>")
        returned = ("ok", (outputs,))
        operation = f"bounded_int_div_rem<{t}, {scalar}>"
    elif is_bits:
        inputs.append((t, "y"))
        operation = "bitwise" if width == 128 else t + "_bitwise"
    else:
        inputs.append((f"NonZero<{t}>", "d"))
        operation = t + "_safe_divmod"

    types, libs, func, signature = text.strip().split("\n\n")
    declared = {}
    for row in types.splitlines():
        match = re.fullmatch(rf"type ({ID}) = (.+) \[storable: (true|false), "
                             r"drop: (true|false), dup: (true|false), zero_sized: (true|false)\];", row)
        require(match, row)
        key, ty, *traits = match.groups()
        require(key not in declared, "type redeclaration")
        declared[key] = (ty, traits)

    @lru_cache(None)
    def lookup(key):
        ty, traits = declared[key]
        if ty in ("RangeCheck", "Bitwise"):
            expect = ("true", "false", "false", "false")
        elif ty.startswith("Const<"):
            expect = ("false",) * 4
        elif ty.startswith("Array<") or ty.startswith("Enum<") or ty.startswith(
                "Struct<ut@Tuple, ") and "Struct<ut@core::panics::Panic>" in [
                    declared[i][0] for i in re.findall(ID, ty)]:
            expect = ("true", "true", "false", "false")
        else:
            expect = ("true", "true", "true",
                      "true" if ty == "Struct<ut@core::panics::Panic>" else "false")
        require(tuple(traits) == expect, ty)
        return expand(ty)

    def expand(s):
        return re.sub(ID, lambda m: lookup(m.group()), s)

    lib = {}
    for row in libs.splitlines():
        match = re.fullmatch(rf"libfunc ({ID}) = (.+);", row)
        require(match, row)
        key, val = match.groups()
        require(key not in lib, "libfunc redeclaration")
        lib[key] = expand(val)

    sig = re.fullmatch(rf"{ID}@F0\((.+)\) -> \((.+)\);", signature)
    require(sig, "signature")
    params = [arg.split(": ") for arg in sig[1].split(", ")]
    require([lookup(ty) for _, ty in params] == [ty for ty, _ in inputs], "inputs")
    require([lookup(i) for i in variables(sig[2])] == [builtin, result_ty], "returns")
    names = [var for var, _ in params]
    require(len(set(names)) == len(names), "aliased parameters")
    live = dict(zip(names, inputs))
    effects, called = [], set()
    label, *code, ret = func.splitlines()
    require(label == "F0:", "entry point")

    def consume(args):
        values = []
        for key in variables(args):
            require(key in live, "undefined value " + key)
            values.append(live.pop(key))
        return values

    for insn in code:
        m = re.fullmatch(rf"({ID})\((.*)\) -> \((.*)\);", insn)
        require(m, insn)
        called.add(m[1])
        op = lib[m[1]]
        args, ids = consume(m[2]), variables(m[3])
        if op == operation:
            index = len(effects)
            ptr, a, b = args
            require(ptr == (builtin, index), "builtin chain")
            if is_bits:
                xy = [(t, "x"), (t, "y")]
                require([a, b] == (xy[::-1] if index == 1 else xy), "bitwise arguments")
                outs = [(t, label) for label in outputs]
            elif family == "fixed":
                require(a == (t, "x") and b == (nz, d), "fixed operands")
                outs = [(qtype, "q"), (rtype, "r")]
            else:
                require(a == (t, "x") and b == (f"NonZero<{t}>", "d"), "division order")
                outs = [(t, "q"), (t, "r")]
            outs.insert(0, (builtin, index+1))
            effects.append(op)
        elif family == "fixed" and op == f"const_as_immediate<{constant}>":
            require(not args, "constant")
            outs = [(nz, d)]
        elif op.startswith("struct_construct<"):
            ty = "Struct<ut@Tuple, " + ", ".join(ty for ty, _ in args) + ">"
            require(op == f"struct_construct<{ty}>", "tuple layout")
            outs = [(ty, tuple(v for _, v in args))]
        elif family == "fixed" and op == f"enum_init<{result_ty}, 0>":
            [(ty, val)] = args
            require(ty == body, "success payload")
            outs = [(result_ty, ("ok", val))]
        else:
            [(ty, val)] = args
            if op == f"store_temp<{ty}>":
                outs = args
            elif ty != builtin and op == f"dup<{ty}>" and ty not in (result_ty,):
                outs = args * 2
            elif ty != builtin and op == f"drop<{ty}>":
                outs = []
            elif family == "fixed" and ty in (qtype, rtype) and op == f"upcast<{ty}, {t}>":
                outs = [(t, val)]
            else:
                raise ValueError("Unhandled or incompatible libfunc " + op)
        require(len(ids) == len(outs), "result arity")
        for key, out in zip(ids, outs):
            require(key not in live, "overwrite")
            live[key] = out

    ret = re.fullmatch(r"return\((.*)\);", ret)
    require(ret, "return terminator")
    n = 1 if shared else len(outputs)
    require(consume(ret[1]) == [(builtin,n), (result_ty,returned)], "return dataflow")
    require(not live and set(lib) == called and len(effects) == n, "coverage")
    return len(effects)
