"""Generate nested regions with observable sequencing and independently checked results."""
import random


class Panic(Exception):
    pass


def checked(total, x, minus, ty):
    out = total - x if minus else total + x
    sign = ty[0] == "i"
    bound = 1 << (int(ty[1:]) - int(sign))
    if out >= bound or out < (-bound if sign else 0):
        op = "sub" if minus else "add"
        reason = "Underflow" if sign and out < 0 else "Overflow"
        raise Panic(f"{ty}_{op} {reason}")
    return out


def tree(rng, kind):
    ty = "u256" if kind < 3 else rng.choice(("i16", "i32", "i64", "i128"))
    n = rng.choice((4, 5, 7, 8, 12, 16))
    width = int(ty[1:]) - int(ty.startswith("i"))
    m = 1 << width
    def draw():
        a = rng.choice((0, 1, m-1, m-2, rng.randrange(m),
                        (1 << (width//2)) + rng.randint(-2, 2)))
        return -a if ty.startswith("i") and rng.getrandbits(1) else a
    vals = [draw() for _ in range(n)]
    if rng.getrandbits(1):
        vals = [x//(n+1) for x in vals]
        if kind == 1:
            vals[0] = m-1
    names = [f"x{i}" for i in range(n)]
    args = ",".join(f"{x}:{ty}" for x in names)
    # Merge adjacent subtrees in source evaluation order.
    nodes = list(zip(names, vals))
    while len(nodes) > 1:
        j = rng.randrange(len(nodes)-1) if kind in (0, 3) else 0
        a, x = nodes[j]
        b, y = nodes[j+1]
        minus = kind == 1 or (kind >= 2 and rng.getrandbits(1))
        try:
            if isinstance(x, Panic) or isinstance(y, Panic):
                result = x if isinstance(x, Panic) else y
            else:
                result = checked(x, y, minus, ty)
        except Panic as exc:
            result = exc
        nodes[j:j+2] = [(f"({a} {'-' if minus else '+'} {b})", result)]
    body, expected = nodes[0]
    return args, ty, body, ",".join(map(str, vals)), expected


def stream(rng, kind):
    n = rng.choice((0, 1, 2, 3, 4, 5, 7, 9, 13, 16, 31))
    xs = [rng.choice((0, 1, 2, rng.randrange(2**32), 2**32-1)) for _ in range(n)]
    if n and rng.randrange(3)==0:
        xs[rng.randrange(n)] = 17
    initial = rng.choice((0, 1, 2**32-1, 2**64-2, rng.randrange(2**64)))
    rate = rng.choice((1, 2, 17, 10000, 2**32-1))
    den = rng.choice((0, 1, 10000, 2**32-1)) if kind != 4 else 1
    action = {
        4:"s += v;",
        5:"s += v * rate / den;",
        6:"if *x == 17 { break; } s += v * rate / den;",
        7:"if *x == 0 { continue; } if *x == 17 { panic_with_felt252('halt'); } s -= v * rate / den;",
    }[kind]
    body = f"for x in xs {{ let v:u64=(*x).into(); {action} }}; s"
    args = "xs:Span<u32>, mut s:u64"
    params = f"array!{xs}.span(),{initial}"
    if kind != 4:
        args += ", rate:u64, den:u64"
        params += f",{rate},{den}"
    s = initial
    try:
        for v in xs:
            if kind == 6 and v == 17:
                break
            if kind == 7:
                if not v:
                    continue
                if v == 17:
                    raise Panic("halt")
            if not den:
                raise Panic("Division by 0")
            amount = v if kind == 4 else (v*rate)//den
            s = checked(s, amount, kind == 7, "u64")
    except Panic as exc:
        s = exc
    return args, "u64", body, params, s


def case(rng, i):
    kind = i%8
    args, ty, expr, params, expected = (tree if kind < 4 else stream)(rng, kind)
    call = f"f_{i}({params})"
    lines = ["#[inline(never)]", f"fn f_{i}({args}) -> {ty} {{ {expr} }}", "#[test]"]
    if isinstance(expected, Panic):
        lines.extend([f"#[should_panic(expected: ('{expected}',))]", f"fn case_{i}() {{ {call}; }}"])
    else:
        lines.append(f"fn case_{i}() {{ assert!({call} == {expected}); }}")
    return "\n".join(lines)


def source(seed):
    rng = random.Random(seed)
    return "\n\n".join(case(rng, i) for i in range(64))+"\n"
