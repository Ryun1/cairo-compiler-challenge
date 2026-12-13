"""Emit typed expression graphs and an independently evaluated test for each graph."""
import random

P = 2**251 + 17 * 2**192 + 1
WIDTHS = (8,16,32,64,128)


class Panic(Exception):
    pass


def evaluate(expr, values, width):
    if isinstance(expr,str):
        return values[expr]
    op,x,y = expr
    if op == "choose":
        return evaluate(x if values["flag"] else y,values,width)
    a,b = evaluate(x,values,width),evaluate(y,values,width)
    if op in ("/","%") and not b:
        raise Panic("Division by 0")
    result = {"+":int.__add__, "-":int.__sub__, "*":int.__mul__, "^":int.__xor__,
              "&":int.__and__, "|":int.__or__, "/":int.__floordiv__, "%":int.__mod__}[op](a,b)
    if width is None:
        return result % P
    if not 0 <= result < 2**width:
        label = {"+":"add","-":"sub"}[op]
        raise Panic(f"u{width}_{label} Overflow")
    return result


def render(expr):
    if isinstance(expr,str):
        return expr
    op,x,y = expr
    if op == "choose":
        return f"(if flag {{ {render(x)} }} else {{ {render(y)} }})"
    return f"({render(x)} {op} {render(y)})"


def graph(rng,i):
    kind = i % 8
    width = WIDTHS[rng.randrange(5)] if kind < 6 else (256 if kind == 6 else None)
    arg = 128 if width == 256 else width
    limit = P if arg is None else 2**arg
    def draw():
        return rng.choice([0,1,limit-1,limit-2,rng.randrange(limit),rng.randrange(1,16)])
    vals = [draw() for _ in range(4)]
    if rng.randrange(3)==0:
        vals = [rng.randrange(0,limit//16) for _ in vals]
    flag = bool(rng.getrandbits(1))
    a,b,c,d = rng.sample(list("abcd"),4)
    if kind==0:
        pool = list("abcd")
        for _ in range(rng.randrange(2,10)):
            first = pool.pop(rng.randrange(len(pool)))
            second = rng.choice(pool)
            pool.append(("+",first,second))
        exprs = [rng.choice(pool), ("+",a,b), ("+",b,a)]
    elif kind==1:
        exprs = [("-",a,("+",b,c)), ("+","v0",b), ("+","v1",c)]
    elif kind==2:
        exprs = [("choose",("+",a,b),("-",a,c)), ("+",a,b), ("-", "v1",b)]
    elif kind==3:
        exprs = [("&",a,b), ("|",b,a), ("^",a,b), ("^","v0","v1")]
    elif kind==4:
        exprs = [("/",a,b), ("%",a,rng.choice([b,c])), ("choose",("%",a,b),("/",d,c))]
    elif kind==5:
        exprs = [("+",("+",a,b),c), ("+",("+",b,c),a), ("-","v1",("+",b,c))]
    elif kind==6:
        exprs = [("/",a,b), ("%",a,b), ("choose",("/",a,c),("%","v0",d))]
    else:
        exprs = [("-",a,b), ("*",("+","v0",c),d), ("+",("*",a,d),("*",("-",c,b),d))]
    names = list("abcd")
    refs = names + ["v0","v1","v2"]
    if width is not None and width != 256:
        for _ in range(rng.randrange(1,5)):
            exprs.append((rng.choice(["+","-","&","^","|","choose"]),rng.choice(refs),f"v{len(exprs)-1}"))
    observed = list(dict.fromkeys([0,1,2,len(exprs)-1]))
    ty = f"u{width}" if width else "felt252"
    aty = f"u{arg}" if arg else "felt252"
    params = ", ".join([f"{k}:{aty}" for k in names]+["flag:bool"])
    body = ["#[inline(never)]", f"fn graph_{i}({params}) -> ({','.join([ty]*len(observed))}) {{"]
    if width==256:
        body.extend(f"    let {k}: u256 = {k}.into();" for k in names)
    body.extend(f"    let v{j} = {render(expr)};" for j,expr in enumerate(exprs))
    body.append("    ("+",".join(f"v{j}" for j in observed)+")\n}")
    body.append("#[test]")
    call = f"graph_{i}({','.join(map(str,vals))},{str(flag).lower()})"
    values = dict(zip(names,vals),flag=flag)
    try:
        for j,expr in enumerate(exprs):
            values[f"v{j}"] = evaluate(expr,values,width)
        expected = tuple(values[f"v{j}"] for j in observed)
        body.append(f"fn case_{i}() {{ assert!({call} == {expected}); }}")
    except Panic as exc:
        body.append(f"#[should_panic(expected: ('{exc}',))]")
        body.append(f"fn case_{i}() {{ {call}; }}")
    return "\n".join(body)


def source(seed):
    rng = random.Random(seed)
    return "\n\n".join(graph(rng,i) for i in range(64))+"\n"
