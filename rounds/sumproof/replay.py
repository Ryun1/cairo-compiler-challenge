"""Replay actual CASM from the first successful add to the final cast or cold entry."""
from collections import Counter

from math_review import A, CAP, P, W, require

# Independent stack and storage segments. R is a distinguished base for
# RC cells. No test uses a span address in this segment.
R = 2**200
GAS = 100_000_000


class Invalid(Exception):
    """An asserted equality or RC bound failed."""


class Program:
    def __init__(self,elem,t,fn,raw,cold):
        self.elem = elem
        self.t = t
        self.fn = fn
        self.words = raw["words"]
        self.start = self.pc(13)
        self.stop = self.pc(69)
        self.cold = self.pc(cold)
        self.header = self.pc(42)
        self.cast = {self.pc(i):(i,limit,offset) for i,limit,offset in
                     [(18,CAP,-1),(28,t,-1),(68,t,-4)]}
        self.reject = {k:self.pc(fn.rows[k].branches[1][0]) for k in (18,28,42,68)}
        self.first_credit = self.words[self.pc(35)+1]
        self.charge = self.words[self.header+8]
        self.later_credit = self.words[self.pc(59)+1]

    def pc(self,i):
        return self.fn.trace[i][1]


def run(p,acc,n,terms,truth=1,fault=None):
    start = 13
    end = (start+n)%P
    stack = {(True,-7):R,(True,-5):start-1,(True,-4):end,(True,-1):1,
             (False,-1):acc,(False,-5 if p.t==W else -6):GAS}
    pc,ap,rc = p.start,0,R+2
    chosen = {}
    witnesses = {}
    reads = []
    visits = 0
    route = None
    raw = p.words

    def put(key,value):
        if key in stack and stack[key]!=value:
            raise Invalid("different value at occupied address")
        stack[key] = value

    def access(offset,fp=False):
        return fp, offset if fp else ap+offset

    while pc not in (p.cold,p.stop):
        visits += 1
        require(visits<=300+32*len(terms),"unbounded replay")
        require(p.start<=pc<p.stop or p.reject[18]<=pc<p.cold,"unverified continuation")
        if pc in p.cast:
            i,t,off = p.cast[pc]
            value = stack[access(off)]
            chosen[i] = value
            flag = value<t
            if fault==(i,"flag"):
                flag = not flag
            put(access(0),truth if flag else 0)
            if not flag:
                witnesses[pc+(2 if t==W else 4)] = (i,t)
        if pc in witnesses:
            i,t = witnesses.pop(pc)
            if t==W:
                x,y = divmod(stack[access(-2)],W)
                base = 3
            else:
                value = stack[access(-1)]
                x = min(W-2,value//A)
                y = value-x*A
                base = 0
            put(access(base),(x+int(fault==(i,"x")))%P)
            put(access(base+1),(y+int(fault==(i,"y")))%P)
        if pc==p.header:
            k = len(reads)
            require(k<=n and route is None,"wrong hot entry")
            state = [stack[access(j)] for j in range(-5,0)]
            expected = [rc,GAS+p.first_credit-k*(p.charge-p.later_credit),
                        start+k,end,acc+sum(reads)]
            require(state==expected,"wrong live state at header")
            put(access(0),truth)
        if pc==p.reject[18]:
            route = "length_fallback"
        if pc==p.reject[28]:
            route = "bound_fallback"

        w = raw[pc]
        a,b,c = [((w>>k)&65535)-32768 for k in (0,16,32)]
        flags = w>>48
        dest = access(a,bool(flags&1))
        lhs = access(b,bool(flags&2))
        if flags in (2566,518,263):
            pc += raw[pc+1] if flags==263 or stack[dest]!=0 else 2
            ap += int(flags==2566)
            continue
        mode = (flags>>2)&7
        op = (flags>>5)&3
        require(flags&16384 and flags&~(16384+2048+127)==0,"unsupported opcode")
        if mode==0:
            addr = stack[lhs]+c
            if addr>=R:
                require(addr==rc and op==0,"nonsequential RC")
                if stack[dest]>=W:
                    raise Invalid("invalid RC")
                rc += 1
            else:
                require(addr==start+len(reads) and len(reads)<len(terms),"bad span read")
                reads.append(terms[len(reads)])
                put(dest,reads[-1])
        else:
            require(mode in (1,2,4) and op in (0,1,2),"unknown arithmetic")
            rhs = raw[pc+1] if mode==1 else stack[access(c,mode==2)]
            if op==0:
                put(dest,rhs)
            elif op==2:
                put(dest,(stack[lhs]*rhs)%P)
            elif lhs not in stack:
                put(lhs,(stack[dest]-rhs)%P)
            else:
                put(dest,(stack[lhs]+rhs)%P)
        ap += (flags>>11)&1
        pc += 1+(mode==1)

    require(chosen[18]==n,"different count")
    if n<CAP:
        require(chosen[28]==acc+n*(p.elem-1),"different upper bound")
    if pc==p.cold:
        expected = "length_fallback" if n>=CAP else "bound_fallback"
        require(route==expected and not reads,"wrong fallback")
        require(n>=CAP or chosen[28]>=p.t,"unexpected rejection")
        require(rc==R+(5 if n>=CAP else 7),"wrong fallback RC count")
        state = [stack[access(j)] for j in range(-5,0)]
        credit = (740 if p.t==W else 640) if n>=CAP else 0
        require(state==[rc,GAS+credit,start,end,acc],
                "changed operands on fallback")
        return route
    require(n==len(reads) and reads==terms,"wrong completed span")
    require(n<CAP and chosen[28]<p.t and chosen[68]==acc+sum(terms)<p.t,"incorrect hot sum")
    width = 1 if p.t==W else 2
    require(rc==R+4+2*width+n+1,"wrong hot RC count")
    require(stack[access(-4-width)]==chosen[68],"incorrect result reference")
    return "fast"


def exercise(p):
    stats = Counter()
    tests = []
    for count in (0,1,2,7,16):
        boundary = p.t-1-count*(p.elem-1)
        for seed in (0,boundary,boundary+1,p.t-1):
            if not 0<=seed<p.t:
                continue
            for term in (0,p.elem-1):
                tests.append((seed,count,[term]*count))
    # Large spans reject before any read. Do not materialize them.
    tests.extend((p.t-1,count,[]) for count in (2**32,CAP-1,CAP,CAP+1,P-1))
    for seed,n,terms in tests:
        for truth in (1,2,P-1):
            kind = run(p,seed,n,terms,truth)
            stats[kind] += 1
        faults = [(18,"flag")]
        if n>=CAP:
            faults.extend([(18,"x"),(18,"y")])
        else:
            faults.append((28,"flag"))
            if kind=="fast":
                faults.append((68,"flag"))
            else:
                faults.extend([(28,"x"),(28,"y")])
        for fault in faults:
            try:
                run(p,seed,n,terms,fault=fault)
            except Invalid:
                stats["rejected"] += 1
            else:
                raise ValueError("accepted changed branch or limb")
    return stats
