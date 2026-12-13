"""Compare one admitted decoder iteration through failure, exhaustion or its tail.

The stack starts at FP=AP=0. External segments are disjoint symbols.
Malformed-field quotient hints and branch witnesses are free variables.
Path conditions include all non-meter RC writes, not model hints.
"""
from dataclasses import dataclass,field
from copy import deepcopy
from collections import Counter
import re

P=2**251+17*2**192+1
M=2**123+17*2**64
ENTRY=32


def require(ok,*details):
    if not ok:
        raise ValueError(details)


def var(name):
    return ((name,1),)


def const(n):
    return (("#",int(n)%P),) if int(n)%P else ()


def plus(x,y,scale=1):
    values=dict(x)
    for k,n in y:
        values[k]=(values.get(k,0)+n*scale)%P
    return tuple(sorted((k,v) for k,v in values.items() if v))


def offset(x,base):
    delta=plus(x,var(base),-1)
    value=dict(delta).get("#",0)
    require(delta==const(value),x,base)
    return value


REF=r'\[(ap|fp) \+ (-?\d+)\]'
CELL=r'\[(?:ap|fp) \+ -?\d+\]'


@dataclass
class Path:
    pc:int=ENTRY
    ap:int=0
    fp:int=0
    calls:list=field(default_factory=list)
    seen:set=field(default_factory=set)
    memory:dict=field(default_factory=lambda:dict(zip(range(-9,0),
        map(var,("rc","gas","start","stop","out","end","count","fp","pc")))))
    condition:list=field(default_factory=list)
    check:list=field(default_factory=list)
    reads:list=field(default_factory=list)
    writes:list=field(default_factory=list)
    witnesses:int=0

    def address(self,cell):
        m=re.fullmatch(REF,cell)
        require(m,cell)
        return (self.ap if m[1]=="ap" else self.fp)+int(m[2])

    def load(self,cell):
        return self.memory[self.address(cell)]

    def put(self,cell,value):
        address=self.address(cell)
        require(address not in self.memory,"double assignment",self.pc,address)
        self.memory[address]=value

    def equation(self,line):
        lhs,rhs=line.split(" = ")
        dest=self.address(lhs)
        m=re.fullmatch(rf'\[({CELL}) \+ (\d+)\]',rhs)
        if m:
            ptr=plus(self.load(m[1]),const(m[2]))
            if dest not in self.memory:
                i=offset(ptr,"start")
                require(i==len(self.reads),"out of order read")
                self.reads.append(i)
                self.put(lhs,var("cell"+str(i)))
                return True
            if "rc" in dict(ptr):
                i=offset(ptr,"rc")
                require(i==len(self.check),"non-consecutive RC")
                self.check.append(self.load(lhs))
                return True
            i=offset(ptr,"end")
            require(i==len(self.writes),"non-consecutive append")
            self.writes.append(self.load(lhs))
            return True
        m=re.fullmatch(rf'({CELL})(?: ([+*]) ({CELL}|-?\d+))?',rhs)
        if m:
            a=m[1]
            if m[2]=="*":
                # A malformed witness has arbitrary quotient. Equations
                # after this one derive and constrain the remainder.
                require(m[3]==str(M) and a=="[ap + 0]" and lhs=="[ap + 2]",line)
                self.put(a,var(f"q{self.witnesses}"))
                self.put(lhs,plus((),self.load(a),M))
                return True
            b=m[3]
            if b and b.startswith("[") and self.address(b) not in self.memory:
                self.put(b,plus(self.load(lhs),self.load(a),-1))
                return True
            add=self.load(b) if b and b.startswith("[") else const(b or 0)
            if self.address(a) not in self.memory:
                self.put(a,plus(self.load(lhs),add,-1))
                return True
            value=plus(self.load(a),add)
        else:
            value=const(int(rhs))
        if dest in self.memory:
            require(line=="[fp + -1] = [fp + -1] + 1" and value!=self.memory[dest],line)
            return False
        self.put(lhs,value)
        return True

    def observe(self,kind):
        size=7 if kind=="tail" else 8
        args=[self.memory[i] for i in range(self.ap-size,self.ap)]
        require(offset(args[0],"rc")==len(self.check))
        offset(args[1],"gas")
        offset(self.check[0],"gas")
        args.pop(1)
        if kind=="tail":
            require(len(self.writes)==3)
            require(args[1:]==[plus(var("start"),const(len(self.reads))),var("stop"),
                               var("out"),plus(var("end"),const(3)),plus(var("count"),const(-1))])
        else:
            require(not self.writes and args[1]==const(0))
            require(args[2:4]==[plus(var("start"),const(len(self.reads))),var("stop")])
            require(args[4] in (const(0),const(1)))
        return (kind,tuple(self.condition),tuple(self.check[1:]),tuple(self.reads),
                tuple(self.writes),tuple(args))


def replay(text):
    code={}
    for line in re.sub(r"%\{.*?%\}\n","",text,flags=re.S).splitlines():
        op,pos=line.rsplit("; // ",1)
        pos=int(pos)
        require(not code or pos>next(reversed(code)))
        code[pos]=op
    nxt=dict(zip(code,list(code)[1:]))
    require(code[15]=="call rel 17" and code[17]=="ret")
    pending=[Path()]
    visits=set()
    outcomes=[]
    while pending:
        p=pending.pop()
        while True:
            i=p.pc
            require(i not in p.seen,"unexpected cycle",i)
            visits.add(i)
            p.seen.add(i)
            op=code[i]
            inc=int(op.endswith(", ap++"))
            op=op.removesuffix(", ap++")
            p.pc=nxt[i]
            if op=="ret":
                require(not inc)
                if p.calls:
                    p.fp,p.pc=p.calls.pop()
                    continue
                outcomes.append(p.observe("return"))
                break
            m=re.fullmatch(r'ap \+= (\d+)',op)
            if m:
                require(not inc)
                p.ap+=int(m[1])
                continue
            m=re.fullmatch(r'call rel (-?\d+)',op)
            if m:
                require(not inc and not p.calls)
                if i+int(m[1])==ENTRY:
                    require(code[nxt[i]]=="ret")
                    outcomes.append(p.observe("tail"))
                    break
                p.calls.append((p.fp,p.pc))
                p.memory[p.ap]=var("saved_fp")
                p.memory[p.ap+1]=var("saved_pc")
                p.ap+=2
                p.fp=p.ap
                p.pc=i+int(m[1])
                continue
            m=re.fullmatch(rf'jmp rel (-?\d+)(?: if ({CELL}) != 0)?',op)
            if m:
                target=i+int(m[1])
                if m[2] is None:
                    p.pc=target
                else:
                    if p.address(m[2]) not in p.memory:
                        require(m[2]=="[ap + 0]" and inc==1)
                        p.witnesses+=1
                        p.put(m[2],var(f"w{p.witnesses}"))
                    value=p.load(m[2])
                    if i==ENTRY:
                        require(m[2]=="[ap + 0]" and inc and target==39)
                        p.pc=target
                    elif all(k=="#" for k,n in value):
                        if value:
                            p.pc=target
                    else:
                        q=deepcopy(p)
                        q.condition.append((value,True))
                        q.pc=target
                        q.ap+=inc
                        pending.append(q)
                        p.condition.append((value,False))
            elif not p.equation(op):
                break
            p.ap+=inc
    return Counter(outcomes),visits
