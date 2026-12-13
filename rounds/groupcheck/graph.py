"""Compare typed paths in actual pre-optimization graphs modulo SSA renaming."""

import re
from dataclasses import dataclass

VAR = re.compile(r"\bv(\d+)\b")
GAS = "match core::gas::withdraw_gas()"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def capture(pattern, s):
    match = re.fullmatch(pattern, s)
    require(match is not None, "unexpected " + s[:130])
    return match.groups()


def refs(s):
    return tuple(int(v) for v in VAR.findall(s))


def variables(s):
    v = refs(s)
    require(", ".join("v" + str(i) for i in v) == s, "bad variables")
    return v


def stmt(s, types):
    left, expr = s.split(" <- ", 1)
    out = refs(left)
    expect = ", ".join("v" + str(i) + ": " + types[i][0] for i in out)
    require(left == "(" + expect + ")", "type or destination changed")
    return out, expr


@dataclass
class Unit:
    name: str
    fid: str
    types: dict
    params: tuple
    blocks: dict

    def signature(self, ids):
        return tuple(self.types[v] for v in ids)

    def transfer(self, ids):
        require(self.signature(ids) == self.signature(self.params), "typed transfer")

    def branch(self, index):
        _statements, end = self.blocks[index]
        require(len(end) >= 4 and end[-1] == "})", "bad branch")
        (test,) = capture(r"Match\((.*) \{", end[0])
        cases = []
        for line in end[1:-1]:
            label, target = capture(r"(.+) => blk(\d+),", line)
            tag, params = capture(r"([^()]+)(?:\((.*)\))?", label)
            cases.append((tag, variables(params or ""), int(target)))
        require(len({tag for tag, _, _ in cases}) == len(cases), "duplicate branch")
        return test, cases


def unit(text, tag):
    relevant = []
    for part in text.split("UNIT ")[1:]:
        rows = [s.strip() for s in part.strip().splitlines() if s.strip()]
        fid, stage, name = rows[0].split(" ", 2)
        if tag != stage or not name.endswith("::{loop#0}"):
            continue
        info = {}
        start = 1
        while rows[start].startswith("VAR "):
            _, index, drop, copy, typ = rows[start].split(" ", 4)
            require(
                int(index) not in info
                and drop in ("true", "false")
                and copy in ("true", "false"),
                "bad variable",
            )
            info[int(index)] = typ, drop, copy
            start += 1
        params = refs(rows[start])
        require(len(set(params)) == len(params), "duplicate parameter")
        require(
            rows[start]
            == "Parameters: " + ", ".join(f"v{i}: " + info[i][0] for i in params),
            "parameters",
        )
        blocks = {}
        ptr = start + 1
        while ptr < len(rows):
            header = rows[ptr]
            index = int(capture(r"blk(\d+)(?: \(root\))?:", header)[0])
            require(
                index not in blocks and (index == 0) == ("root" in header),
                "entry block",
            )
            require(rows[ptr + 1] == "Statements:", "missing statements")
            end = rows.index("End:", ptr + 2)
            statements = [stmt(s, info) for s in rows[ptr + 2 : end]]
            ptr = end + 1
            while ptr < len(rows) and not rows[ptr].startswith("blk"):
                ptr += 1
            blocks[index] = (statements, rows[end + 1 : ptr])
        relevant.append(Unit(name, fid, info, params, blocks))
    require(len(relevant) == 1, "expected one direct loop")
    return relevant[0]


def goto(line, env, u):
    dst, mapping = capture(r"Goto\(blk(\d+), \{(.*?)\}\)", line)
    values = {}
    for pair in mapping.split(", ") if mapping else ():
        src, out = map(int, capture(r"v(\d+) -> v(\d+)", pair))
        require(out not in values and u.types[src] == u.types[out], "bad rebinding")
        values[out] = env[src]
    return int(dst), env | values


def identity(u, idx, value, visited):
    """Panic lowering must only rewrap the final recursive result."""
    test, arms = u.branch(idx)
    require(test == f"match_enum(v{value})", "non-tail dependency")
    require(
        [tag for tag, _, _ in arms] == ["PanicResult::Ok", "PanicResult::Err"],
        "panic arms",
    )
    for tag, (arg,), dst in arms:
        ty = u.types[arg]
        env = {arg: ("payload", ty)}
        seen = set()
        while True:
            require(dst not in seen, "cyclic continuation")
            seen.add(dst)
            visited.add(dst)
            ops, [end] = u.blocks[dst]
            for outputs, op in ops:
                if op.startswith("struct_destructure("):
                    inp = variables(capture(r"struct_destructure\((.*)\)", op)[0])
                    require(
                        len(inp) == 1 and env[inp[0]] == ("payload", ty),
                        "not an identity payload",
                    )
                    for i, var in enumerate(outputs):
                        env[var] = (i, len(outputs), u.types[var])
                elif op.startswith("struct_construct("):
                    fields = variables(capture(r"struct_construct\((.*)\)", op)[0])
                    require(
                        fields
                        and all(
                            env[v] == (i, len(fields), u.types[v])
                            for i, v in enumerate(fields)
                        ),
                        "permuted result",
                    )
                    [out] = outputs
                    require(u.types[out] == ty, "reconstructed type")
                    env[out] = ("payload", ty)
                else:
                    [out] = outputs
                    [arg] = variables(capture(re.escape(tag) + r"\((.*)\)", op)[0])
                    require(
                        env[arg] == ("payload", ty) and u.types[out] == u.types[value],
                        "changed tag",
                    )
                    env[out] = "return"
            if end.startswith("Goto"):
                dst, env = goto(end, env, u)
            else:
                [v] = variables(capture(r"Return\((.*)\)", end)[0])
                require(env[v] == "return", "nonidentity continuation")
                break


def traces(u, count):
    """Unfold the one-body reference before the final recursive call.

    All operations and branches remain ordered. Each binding is renamed
    by its defining event and result position. A transparent Goto changes
    local bindings simultaneously. Only the additional implicit group
    payments are skipped when expanding the reference.
    """
    require(count > 0 and not u.blocks[0][0], "unexpected entry")
    test, arms = u.branch(0)
    require(
        test == GAS and [tag for tag, _, _ in arms] == ["Option::Some", "Option::None"],
        "missing implicit gas",
    )
    first = arms[0][2]
    require(not arms[0][1] and not arms[1][1], "gas payload")
    visited, paths = set(), []
    initial = {v: ("input", k) for k, v in enumerate(u.params)}

    def symbolic(expr, env):
        return VAR.sub(lambda m: repr(env[int(m[1])]), expr)

    def define(out, env, events):
        require(
            len(set(out)) == len(out) and not set(out).intersection(env),
            "variable overwritten",
        )
        return env | {v: ("event", len(events), i) for i, v in enumerate(out)}

    def walk(i, env, events, seen, left):
        require(i not in seen, "cycle inside an unrolled path")
        visited.add(i)
        seen = seen | {i}
        statements, end = u.blocks[i]
        for j, (out, op) in enumerate(statements):
            if op.startswith(u.name + "("):
                require(j == len(statements) - 1 and len(out) == 1, "not a tail call")
                require(op.endswith(")"), "malformed recursive call")
                ids = variables(op[len(u.name) + 1 : -1])
                u.transfer(ids)
                identity(u, i, out[0], visited)
                args = tuple(env[v] for v in ids)
                if left == 1:
                    paths.append(events + (("tail", args),))
                else:
                    walk(
                        first,
                        dict(zip(u.params, args, strict=True)),
                        events,
                        set(),
                        left - 1,
                    )
                return
            event = ("statement", symbolic(op, env), u.signature(out))
            env = define(out, env, events)
            events += (event,)
        if end[0].startswith("Goto"):
            [line] = end
            target, env = goto(line, env, u)
            walk(target, env, events, seen, left)
        elif end[0].startswith("Return"):
            [line] = end
            paths.append(events + (("return", symbolic(line, env)),))
        else:
            test, cases = u.branch(i)
            for tag, ids, dst in cases:
                event = ("match", symbolic(test, env), tag, u.signature(ids))
                walk(dst, define(ids, env, events), events + (event,), seen, left)

    walk(0, initial, (), set(), count)
    require(visited == set(u.blocks), "unvisited block")
    require(
        sum(path[-1][0] == "tail" for path in paths) == 1, "nonunique recursive path"
    )
    return paths
