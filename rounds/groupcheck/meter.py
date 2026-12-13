"""Account for each withdrawal, credit, transfer and gas result."""

import re
from dataclasses import dataclass

from graph import require
from machine import Projection, meter, move
from receipt import parse


@dataclass
class Schedule:
    fid: str
    width: int
    pc: int
    fail: int
    charge: int
    words: list
    paths: dict
    covered: int
    sites: list


def inspect(program, fid, k):
    types, funcs = parse(program)
    words = program["words"]
    projection = Projection(words, funcs)
    [f] = [g for g in funcs.values() if g.signature[0] == fid]
    size = lambda t: program["sizes"][str(t)]
    width = sum(size(t) for _, t in f.params)
    return_width = sum(map(size, f.signature[2]))
    (rcid, rc), (gid, gas) = f.params[:2]
    for t, n in ((rc, "RangeCheck"), (gas, "GasBuiltin")):
        require(
            size(t) == 1
            and types[t]
            == n + " [storable: true, drop: false, dup: false, zero_sized: false]",
            "meter types",
        )
    require(f.signature[2][:2] == (rc, gas), "return implicits")
    require(
        f.rows[0].op == "disable_ap_tracking" and f.trace[0][1] == f.trace[0][2],
        "entry",
    )
    require(
        [i for i, row in enumerate(f.rows) if row.op == "withdraw_gas"] == [1],
        "implicit debit",
    )
    header = f.rows[1]
    require(header.args == (rcid, gid) and header.branches[0][0] is None, "gas input")
    fail = f.trace[header.branches[1][0]][1]
    _, pc, stop, inputs, outputs = f.trace[1]
    offset = -width - 2
    src_rc = f"[fp + {offset}]"
    src_g = f"[fp + {offset + 1}]"
    require(inputs == [[rc, [src_rc]], [gas, [src_g]]], "entry refs")
    require(
        outputs
        == [[[rc, [src_rc + " + 1"]], [gas, [g]]] for g in ("[ap + -1]", src_g)],
        "exit refs",
    )
    debit = words[pc + 8]
    require(words[pc:stop] == meter(width, pc, fail, debit), "meter words")
    changes = [projection.deltas(f, i) for i in range(len(f.rows))]
    require(changes[1] == [2, 2], "meter AP")
    require(sum(s.op == f.recurse for s in f.rows) == 1, "single tail")
    paths = {}
    seen = set()
    sites = set(range(pc, stop))
    work = [(0, dict(f.params), 0, ("fp", offset + 1, 0), None, 0, 0, None)]
    while work:
        i, live, ap, cell, paid, credit, pops, reason = work.pop()
        seen.add(i)
        row = f.rows[i]
        _, a, b, args, branches = f.trace[i]
        code = words[a:b]
        for v, (ty, _) in zip(row.args, args, strict=True):
            require(live.pop(v, None) == ty, "missing or mistyped input")
        if row.op.startswith("array_snapshot_pop_front<"):
            require(paid and reason is None, "unexpected pop")
            pops += 1
        if row.op == f.recurse:
            require(
                paid and pops == k and credit == 0 and reason is None,
                "premature recursion",
            )
            require(
                tuple(t for t, _ in args) == tuple(t for _, t in f.params),
                "argument types",
            )
            require(
                [x for _, cells in args for x in cells]
                == [f"[ap + {n}]" for n in range(-width, 0)],
                "call frame",
            )
            reason = "tail"
            sites.update(range(a, b))
        if row.op == "return":
            require(
                not live and tuple(t for t, _ in args) == f.signature[2], "result types"
            )
            require(
                [x for _, cells in args for x in cells]
                == [f"[ap + {n}]" for n in range(-return_width, 0)],
                "return frame",
            )
            require(paid is not None and reason is not None, "exit")
            if reason != "tail":
                require(
                    f.rows[i - 1].op == f"store_temp<[{f.signature[2][-1]}]>",
                    "result store",
                )
                tag = f.trace[i - 1][3][0][1][0]
                require(
                    tag == ("0" if reason in ("empty", "break") else "1"), "exit tag"
                )
            else:
                require(ap is None and f.rows[i - 1].op == f.recurse, "tail return")
            key = (pops, reason)
            require(key not in paths, "duplicate path")
            paths[key] = credit
            sites.update(range(a, b))
        charges = [cells for t, cells in args if t == gas]
        if charges and ap is not None:
            base, index, pending = cell
            off = index - ap if base == "ap" else index
            addr = f"[{base} + {off}]"
            expr = addr + (f" + {pending}" if pending else "")
            require(charges == [[expr]], "stale gas cell")
            if row.op == "redeposit_gas":
                require(
                    paid and not code and credit == 0 and pending == 0,
                    "unexpected credit",
                )
                [[(ty, [out])]] = branches
                require(ty == gas, "redeposit type")
                if out != addr:
                    credit = int(re.fullmatch(re.escape(addr) + r" \+ (\d+)", out)[1])
                    require(0 < credit < 2**64, "excessive credit")
                cell = (base, index, credit)
            elif row.op == f"store_temp<[{gas}]>":
                require(
                    code == move(base, off, pending)
                    and branches == [[[gas, ["[ap + -1]"]]]],
                    "gas copy",
                )
                sites.update(range(a, b))
                cell = ("ap", ap, 0)
            else:
                require(
                    row.op in ("withdraw_gas", f.recurse, "return") and pending == 0,
                    "gas observer",
                )
        for j, ((dst, outputs), refs, inc) in enumerate(
            zip(row.branches, branches, changes[i], strict=True)
        ):
            after = live.copy()
            for v, (ty, _) in zip(outputs, refs, strict=True):
                require(v not in after, "live overwrite")
                after[v] = ty
            require(list(after.values()).count(gas) == 1, "gas ownership")
            to = dst if dst is not None else i + 1
            require(i < to < len(f.rows), "unexpected edge")
            dest, success, exit_kind = cell, paid, reason
            if row.op == "withdraw_gas":
                success = j == 0
                if success:
                    dest = ("ap", 1, 0)
                else:
                    exit_kind = "denied"
            elif len(row.branches) > 1:
                require(paid and reason is None, "branch on stopped path")
                if row.op.startswith("array_snapshot_pop_front<"):
                    if j == 1:
                        exit_kind = "empty"
                elif "overflowing_add" in row.op:
                    if j:
                        exit_kind = "overflow" + str(j)
                elif row.op == "u32_is_zero":
                    if not j:
                        exit_kind = "break"
                else:
                    raise ValueError("unexpected branch " + row.op)
            work.append(
                (
                    to,
                    after,
                    None if inc is None else ap + inc,
                    dest,
                    success,
                    credit,
                    pops,
                    exit_kind,
                )
            )
    require(len(seen) == len(f.rows), "unreachable row")
    require(
        paths[0, "denied"] == paths[k, "tail"] == 0, "charged denial or tail refund"
    )
    return Schedule(
        fid,
        width,
        pc,
        fail,
        debit,
        words[pc:stop],
        paths,
        f.trace[-1][2] - pc,
        sorted(sites),
    )
