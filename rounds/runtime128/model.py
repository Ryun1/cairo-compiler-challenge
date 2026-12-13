"""Small operational replay of the 17-word checked fragment over adversarial witnesses."""
from collections import Counter
from itertools import product
import random

from check_site import cell, pointer, require

P = 2**251 + 17*2**192 + 1
W, ROOT = 2**128, 2**64


def expected(x, d, flag):
    q, r = divmod(x, d)
    small = q if flag else d
    return [r+1, d-(r+1), flag, W-ROOT+small, d*q, q, r]


def value(ref, ap):
    reg, off = ref
    return reg, ap+off if reg == "ap" else off


def execute(site, code, x, d, scratch, skip=None):
    """Return (accepted, RC values, visited PCs). Reject all unsatisfied assertions.

    This subset uses field operands, disjoint incoming AP and FP cells,
    and one separate fresh range-check segment. Inputs and temporaries are
    pre-assigned. The flag need only be a canonical field representative.
    """
    address, xref, dref, out, quotient, remainder = site["cells"]
    ptr, idx = pointer(address)
    ptr1, end = pointer(out)
    require(len(scratch) == 7 and all(0 <= a < P for a in scratch), "invalid field witness")
    memory = {cell(xref): x, cell(dref): d}
    memory.update({("ap", i): v for i,v in enumerate(scratch)})
    require(len(memory) == 9 and ptr not in memory, "unexpected input alias")
    pc, ap = 0,0
    checks, trace = [], []
    while pc < len(code):
        require(0 <= pc < 17 and pc not in trace, "invalid control flow")
        trace.append(pc)
        w = code[pc]
        a,b,c = [((w >> k) & 65535) - 32768 for k in (0,16,32)]
        flags = w >> 48
        target = value(("fp" if flags & 1 else "ap", a), ap)
        op0 = value(("fp" if flags & 2 else "ap", b), ap)
        imm = (flags >> 2) & 7
        if flags == 2566:  # jnz rel immediate, AP++
            require((b,c)==(-1,1), "invalid conditional jump")
            pc += code[pc+1] if memory[target] != 0 else 2
            ap += 1
            continue
        if flags == 263:  # jump rel immediate
            require((a,b,c)==(-1,-1,1), "invalid jump")
            pc += code[pc+1]
            continue
        require(flags & 16384 and flags & ~(16384+2048+127) == 0, "wrong opcode")
        observed = memory[target]
        op = (flags >> 5) & 3
        if imm == 0:
            require(op == 0 and op0 == ptr and c == idx+len(checks), "wrong RC address")
            if skip != len(checks) and observed >= W:
                return False,checks,trace
            checks.append(observed)
        else:
            require(imm in (1,2,4) and op in (1,2), "unsupported arithmetic")
            if imm == 1:
                require(c == 1, "bad immediate")
                val = code[pc+1]
            else:
                val = memory[value(("fp" if imm == 2 else "ap",c),ap)]
            result = memory[op0] + val if op == 1 else memory[op0] * val
            if observed != result % P:
                return False,checks,trace
        pc += 2 if imm == 1 else 1
        ap += (flags >> 11) & 1
    require(pc == 17 and ap == 7 and len(checks) == 4, "wrong final state")
    require(value(ptr1,ap) == ptr and end == idx+4, "wrong final pointer")
    require([memory[value(cell(r),ap)] for r in (quotient,remainder)] == scratch[5:],
            "wrong return cells")
    return True,checks,trace


def exercise(site, code):
    stats = Counter()
    # Avoid randomized stdlib sampling changes across Python versions.
    edge_x = (0,1,2,ROOT-1,ROOT,ROOT+1,W-2,W-1)
    edge_d = (1,2,3,ROOT-1,ROOT,ROOT+1,W-2,W-1)
    rng = random.Random(7021)
    random_pairs = [(rng.getrandbits(128),1+rng.getrandbits(n)) for n in (16,64,127)
                    for _ in range(64)]
    for x,d in list(product(edge_x,edge_d))+random_pairs:
        q,r = divmod(x,d)
        allowed = 0
        for flag in (0,1,2,P-1):
            scratch = expected(x,d,flag)
            ok, checks, trace = execute(site,code,x,d,scratch)
            require(ok == ((q if flag else d) < ROOT), "flag admissibility")
            if not ok:
                stats["wrong_branch"] += 1
                continue
            allowed += 1
            path = [0,1,2,4,5,6] + ([12] if flag else [8,10]) + [14,15,16]
            require(trace == path, "unexpected executed path")
            require(checks == [q,r,d-r-1,scratch[3]], "unexpected RC values")
            stats["nonzero" if flag else "zero"] += 1
            for j in (0,1,3,4,5,6):
                malformed = scratch.copy()
                malformed[j] = (scratch[j]+1) % P
                require(not execute(site,code,x,d,malformed)[0], "incorrect witness passed")
                stats["wrong_cell"] += 1
        require(allowed, "no admissible flag")
        stats["inputs"] += 1

    # Match the checked counterexamples in Runtime.lean in actual AP order.
    d = 2**124
    q,r = divmod(P,d)
    malformed = [
        (1,2,[1,1,0,W-ROOT+2,1,(P+1)//2,0]),
        (0,1,[0,1,0,W-ROOT+1,1,1,P-1]),
        (1,1,[2,P-1,1,W-ROOT,0,0,1]),
        (0,d,[r+1,d-r-1,0,W-ROOT+d,d*q,q,r]),
    ]
    for i,(x,d,buf) in enumerate(malformed):
        require(tuple(buf[5:]) != divmod(x,d), "honest counterexample")
        require(not execute(site,code,x,d,buf)[0], "unsound complete program")
        require(execute(site,code,x,d,buf,skip=i)[0], "counterexample blocked")
        stats["necessary_rc"] += 1
    return stats
