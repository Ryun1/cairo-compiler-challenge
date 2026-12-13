"""Symbolically replay the checked callers with each certified site summarized."""
from dataclasses import dataclass

from check_site import require, cell, pointer

PANIC = int.from_bytes(b"Division by 0", "big")


@dataclass(frozen=True)
class Ptr:
    segment: str
    offset: int = 0

    def __add__(self, n):
        require(type(n) is int, "nonconstant pointer displacement")
        return Ptr(self.segment, self.offset+n)


def decompose(a, d):
    require(d in ("d", "z"), "unproven nonzero divisor")
    return ("quot", a, d), ("rem", a, d)


def symbolic(name, record, zero):
    raw = record["words"]
    sites = {s["start"]:s for s in record["sites"]}
    require(len(sites) == len(record["sites"]), "duplicate sites")
    length = len(sites)
    pc, fp, ap = 0,0,0
    stack = {-1:"end",-2:"caller"}
    rc, arr = Ptr("range"), Ptr("panic")
    d = 0 if zero else "d"
    args = [rc,"x",d] + (["z"] if name == "chain" else [])
    for i,arg in enumerate(args):
        stack[i-(len(args)+2)] = arg
    seen, active, hints, payload = set(),[],[],{}
    regions = {i for s in sites.values() for i in range(s["start"],s["end"])}

    def write(at,item):
        require(at not in stack, "non-fresh store")
        stack[at] = item

    def read(ref):
        reg, offset = ref
        return stack[(ap if reg == "ap" else fp)+offset]

    def index(fp_mode, offset):
        return (fp if fp_mode else ap)+offset

    def consume(n):
        require(0 < n <= len(raw)-pc, "out of bounds")
        require(not seen.intersection(range(pc,pc+n)), "overlapping execution")
        seen.update(range(pc,pc+n))

    while pc != "end":
        require(type(pc) is int and 0 <= pc < len(raw), "bad program counter")
        if pc in sites:
            site = sites[pc]
            require(not zero, "entered division on zero")
            active.append(pc)
            consume(17)
            addr, x, y, post, q, r = site["cells"]
            src, idx = pointer(addr)
            pre = read(src) + idx
            require(pre == rc + 4*(len(active)-1), "discontinuous RC pointer")
            quotient, remainder = decompose(read(cell(x)),read(cell(y)))
            # Only the proved output locations are available to the caller.
            # Do not expose scratch temporaries as returned values.
            ap += 7
            out, end = pointer(post)
            require(read(out) + end == pre + 4, "incorrect RC step")
            for ref, result in [(cell(q),quotient),(cell(r),remainder)]:
                require(ref[0] == "ap" and -7 <= ref[1] < 0, "dead cell")
                write(ap+ref[1],result)
            pc += 17
            continue

        require(pc not in regions, "entered middle of site")
        word = raw[pc]
        a,b,c = [((word>>k)&65535)-32768 for k in (0,16,32)]
        flags = word>>48
        dst = index(flags&1,a)
        op0 = index(flags&2,b)
        size = 2 if flags&4 else 1
        consume(size)
        if flags == 519:
            require(pc == 0 and (a,b,c)==(-3,-1,1) and stack[dst] == d, "unexpected JNZ")
            pc += 2 if zero else raw[pc+1]
            continue
        if flags == 1031:
            require((a,b,c)==(-1,-1,1), "bad AP advance")
            advance = raw[pc+1]
            require(1 <= advance <= 64, "unexpected AP advance")
            if pc == len(raw)-7:
                require(zero and advance == 1, "wrong panic allocation")
                hints.append((pc,"alloc"))
                write(ap,arr)
            ap += advance
        elif flags == 4356:
            require((a,b,c)==(0,1,1) and zero, "unexpected call")
            write(ap,fp)
            write(ap+1,pc+2)
            ap += 2
            fp = ap
            pc += raw[pc+1]
            continue
        elif flags == 8331:
            require((a,b,c)==(-2,-1,-1), "bad return")
            fp, pc = stack[fp-2], stack[fp-1]
            continue
        elif flags == 16385:
            require(stack[op0] == arr and c == 0 and not payload, "bad panic store")
            payload[0] = stack[dst]
        elif flags in (18470,18468):
            require(a == 0 and c == 1 and isinstance(stack[op0],Ptr), "bad pointer addition")
            write(dst,stack[op0] + raw[pc+1])
            ap += 1
        elif flags in (18450,18442):
            require(a == 0 and b == -1, "unsupported copy")
            write(dst,stack[index(flags&8,c)])
            ap += 1
        elif flags == 18438:
            require((a,b,c)==(0,-1,1), "bad immediate")
            write(dst,raw[pc+1])
            ap += 1
        else:
            raise ValueError(f"unsupported flags {flags} at {pc}")
        pc += size

    require(fp == "caller", "frame not restored")
    guarded = name in ("guard","rate","both")
    q, r = decompose("x","d")
    a, b = decompose(q,"z")
    body = {"divide":[q,r], "chain":[a,b,r], "guard":[0,q,r],
            "rate":[0,q,0], "both":[0,q,0,r,0]}[name]
    if zero:
        require(guarded and not active and payload == {0:PANIC}, "wrong panic")
        # Enum padding is neither accessible to the caller nor part of the payload.
        require([stack[ap-1-len(body)],stack[ap-len(body)],stack[ap-2],stack[ap-1]]
                == [rc,1,arr,arr+1], "incorrect panic result layout")
        require(hints == [(len(raw)-7,"alloc")], "missing allocation")
    else:
        require(not hints and not payload and active == sorted(sites), "unaccounted calls")
        result = [stack[i] for i in range(ap-1-len(body),ap)]
        require(result == [rc+4*length]+body, "wrong typed outputs")
    return seen


def check(name, record):
    guarded = name in ("guard","rate","both")
    pcs = symbolic(name,record,False)
    if guarded:
        pcs |= symbolic(name,record,True)
    require(pcs == set(range(len(record["words"]))), "unvisited wrapper words")
    hints = [s["hints"][1:-1] for s in record["sites"]]
    if guarded:
        hints.append("("+str(len(record["words"])-7)+", [Core(Core(AllocSegment { dst: "
                     "CellRef { register: AP, offset: 0 } }))])")
    require(record["hints"] == "["+", ".join(hints)+"]", "foreign hints")


def instruction(line):
    import re
    import assembly
    cond = re.fullmatch(r"jmp rel (\d+) if (.+) != 0(, ap\+\+)?;",line)
    if cond:
        base,a = assembly.operand(cond[2])
        flags = 512+4+2+base+2048*int(bool(cond[3]))
        return [assembly.instruction(a,-1,1,flags),int(cond[1])]
    step = re.fullmatch(r"(ap \+=|jmp rel|call rel) (\d+);",line)
    if step:
        fields = {"ap +=":(-1,-1,1,1024+4+2+1),
                  "jmp rel":(-1,-1,1,256+4+2+1),"call rel":(0,1,1,4096+256+4)}
        return [assembly.instruction(*fields[step[1]]),int(step[2])]
    return assembly.assemble(line)


def reassemble(name, record):
    words, hints = [], []
    for line in record["casm"].splitlines():
        if line.startswith("%{"):
            hints.append((len(words),line))
        else:
            words.extend(instruction(line))
    wanted = []
    for site in record["sites"]:
        pc = site["start"]
        x,d = site["cells"][1:3]
        wanted.extend([
            (pc, "%{ (memory[ap + 5], memory[ap + 6]) = divmod(memory"+x+", memory"+d+") %}"),
            (pc+6, "%{ memory[ap + -3] = memory[ap + 0] < 18446744073709551616 %}"),
        ])
    if name in ("guard","rate","both"):
        wanted.append((len(words)-7,"%{ memory[ap + 0] = segments.add() %}"))
    require(words == record["words"], "CASM reassembly mismatch")
    require(hints == wanted, "CASM hint metadata mismatch")


def certify(arm, name, record, labels):
    """Lean obligations for the whole caller under the certified macro-step model."""
    image = f"img_{arm}_{name}"
    guarded = name in ("guard","rate","both")
    words = record["words"]
    alloc = "some "+str(len(words)-7) if guarded else "none"
    lines = [
        f'def {image} : Caller.Image := ⟨{words},[{",".join(labels)}],{alloc}⟩',
        f"theorem caller_{arm}_{name} : Caller.Complete {image} .{name} :="
        " Caller.complete _ _ (by decide +kernel)",
        f"#print axioms caller_{arm}_{name}",
    ]
    regions = {i for s in record["sites"] for i in range(s["start"],s["end"])}
    edits = []
    for i in range(len(words)):
        if i in regions:
            continue
        bad = words.copy()
        bad[i] ^= 1
        edits.append("words := "+str(bad))
    # Corrupt the coordinates of a returned value without changing the opcode.
    idx = next(i for i in reversed(range(len(words))) if i not in regions and
               words[i] >> 48 == 18450 and (not guarded or i < len(words)-12))
    bad = words.copy()
    bad[idx] += 1 << 32
    edits.append("words := "+str(bad))
    edits.append("sites := []")
    if guarded:
        edits.append("alloc := none")
    for edit in edits:
        lines.append(f"example : ({{ {image} with {edit} }} : Caller.Image).valid .{name} = false"
                     " := by decide +kernel")
    return lines,len(edits)


def equivalent(left,right,name):
    theorem = f"equivalent_{left}_{right}_{name}"
    return [
        f"theorem {theorem} : ∀ a b c, Caller.Inputs .{name} a b c → ∀ obs,",
        f"    Caller.returns img_{left}_{name} .{name} a b c obs ↔",
        f"    Caller.returns img_{right}_{name} .{name} a b c obs :=",
        f"  Caller.equivalent _ _ _ caller_{left}_{name} caller_{right}_{name}",
        f"#print axioms {theorem}",
    ]
