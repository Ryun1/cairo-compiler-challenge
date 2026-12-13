"""Inspect every path through one emitted u64 dispatch, group and scalar suffix.

Addresses and field expressions are symbolic. Assumptions include typed, bounded
immutable spans and disjoint stack and builtin segments. The two input segments
may alias; treating their reads as independent symbols only strengthens the test.
"""
from dataclasses import dataclass, field
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"serde"))
from replay import CELL, Path as Frame, const, offset, plus, require, var
sys.path.insert(0,str(HERE.parent/"bytestream"))
from bytecode import parse

RC,GAS,L,LE,R,RE=map(var,("rc","gas","x","X","y","Y"))
SPAN=[L,LE,R,RE]
H=2**128
N=plus(LE,L,-1)
M=plus(RE,R,-1)
DIFF=plus(N,M,-1)


def add(x,k):
    return plus(x,const(k))


def pair(i):
    return [var("a"+str(i)),var("b"+str(i))]


def compare(i):
    x,y=pair(i)
    return plus(x,y,-1)


@dataclass
class State(Frame):
    shift:int=0
    memory:dict=field(default_factory=lambda:dict(zip(range(-8,0),[RC,GAS,*SPAN,var("fp"),var("pc")])))

    def assign(self,op):
        match=re.fullmatch(rf"({CELL}) = \[({CELL}) \+ (\d+)\]",op)
        if not match:
            require(self.equation(op))
            return
        dst,ptr,shift=match.groups()
        addr=add(self.load(ptr),int(shift))
        if "rc" in dict(addr):
            require(offset(addr,"rc")==len(self.check))
            self.check.append(self.load(dst))
        elif addr==var("error"):
            self.writes.append(self.load(dst))
        else:
            i,j=divmod(len(self.reads),2)
            require(addr==add((L,R)[j],i),"unexpected read",addr)
            self.reads.append(addr)
            self.put(dst,pair(i)[j])

    def run(self,code,nxt,case,alias=None):
        self.pc,decisions,checks,lanes,tgt,refund=case
        while True:
            i=self.pc
            require(i not in self.seen)
            self.seen.add(i)
            if alias and i==alias[0]:
                require(self.load(alias[1])==self.load(alias[2])==var("error"))
            op=code[i]
            self.pc=nxt.get(i)
            inc=int(op.endswith(", ap++"))
            op=op.removesuffix(", ap++")
            if op=="ret":
                require(not inc)
                if self.calls:
                    self.fp,self.pc=self.calls.pop()
                    continue
                require(tgt in ("panic","true","false"))
                break
            if op.startswith("ap += "):
                require(not inc)
                if i==333+self.shift:
                    require(op=="ap += 1" and len(self.calls)==2)
                    self.put("[ap + 0]",var("error"))
                else:
                    require(i==293+self.shift and op=="ap += 3")
                self.ap+=int(op[6:])
                continue
            m=re.fullmatch(r'call rel (-?\d+)',op)
            if m:
                dest=i+int(m[1])
                require(not inc)
                if dest-self.shift in (70,250):
                    require(not self.calls and code[self.pc]=="ret" and tgt==dest)
                    self.seen.add(self.pc)
                    break
                require(dest-self.shift in (328,333) and len(self.calls)<2)
                self.calls.append((self.fp,self.pc))
                self.put("[ap + 0]",var("saved_fp"))
                self.put("[ap + 1]",var("saved_pc"))
                self.ap+=2
                self.fp=self.ap
                self.pc=dest
                continue
            m=re.fullmatch(rf"jmp rel (-?\d+)(?: if ({CELL}) != 0)?",op)
            if m:
                jump=True
                if m[2]:
                    ref=m[2]
                    expected,jump=decisions[len(self.condition)]
                    if expected is None:
                        require(inc and ref=="[ap + 0]")
                        self.put(ref,var("h"+str(i)))
                    else:
                        require(self.load(ref)==expected)
                    self.condition.append(self.load(ref))
                if jump:
                    self.pc=i+int(m[1])
            else:
                self.assign(op)
            self.ap+=inc
        require(len(self.condition)==len(decisions))
        require(self.check==checks and len(self.reads)==2*lanes)
        args=[add(RC,len(checks)),add(GAS,refund)]
        if tgt=="panic":
            require(self.writes==[const(int.from_bytes(b"Out of gas","big"))])
            args.extend([const(1),var("error"),add(var("error"),1)])
        elif tgt in ("true","false"):
            require(not self.writes)
            args.extend([const(0),const(0),const(int(tgt=="true"))])
        else:
            require(not self.writes)
            args.extend([add(L,lanes),LE,add(R,lanes),RE])
        actual=[self.memory[j] for j in range(self.ap-len(args),self.ap)]
        require(actual==args,case,actual,args)
        return self.seen


def paths():
    # Each tuple specifies the exact symbolic branch conditions and final
    # range-check equations. None introduces a fresh, unrestricted hint.
    yield (0,[(DIFF,True)],[],0,"false",3170)
    yield (0,[(DIFF,False),(N,False)],[],0,"true",2770)
    yield (0,[(DIFF,False),(N,True),(M,False)],[],0,"false",2470)
    for unequal in [True,False]:
        pred=[(DIFF,False),(N,True),(M,True),(compare(0),unequal)]
        yield (0,pred,[],1,"false" if unequal else 70,2070 if unequal else 0)
    for entry,cost in [(70,6110),(250,2070)]:
        yield (entry,[(None,False)],[add(GAS,H-cost)],0,"panic",0)
    checks=[add(GAS,-2070)]
    yield (250,[(None,True),(N,False)],checks,0,"true",700)
    yield (250,[(None,True),(N,True),(M,False)],checks,0,"false",270)
    for unequal in [True,False]:
        pred=[(None,True),(N,True),(M,True),(compare(0),unequal)]
        yield (250,pred,checks,1,"false" if unequal else 250,0 if unequal else -2070)
    checks=[add(GAS,-6110)]
    yield (70,[(None,True),(None,False)],[*checks,plus(const(7),N,-1)],0,250,-1740)
    checks.append(add(N,-8))
    yield (70,[(None,True)]*2+[(None,False)],[*checks,plus(const(7),M,-1)],0,"false",-40)
    checks.append(add(M,-8))
    same=[(None,True)]*3
    for lane in range(8):
        yield (70,[*same,(compare(lane),True)],checks,lane+1,"false",-440-500*lane)
        same.append((compare(lane),False))
    yield (70,same,checks,8,70,-6110)


def two_paths():
    # Same admitted eight-pair and suffix helpers after the new wrapper.
    for entry,cond,rc,lanes,tgt,refund in paths():
        if entry:
            yield (entry+41,cond,rc,lanes,tgt+41 if isinstance(tgt,int) else tgt,refund)
    yield (0,[(DIFF,True)],[],0,"false",4470)
    pred=[(DIFF,False)]
    for i,(left,right,diff) in enumerate([(4070,3770,3370),(2970,2370,2070)]):
        yield (0,[*pred,(add(N,-i),False)],[],i,"true",left)
        pred.append((add(N,-i),True))
        yield (0,[*pred,(add(M,-i),False)],[],i,"false",right)
        pred.append((add(M,-i),True))
        yield (0,[*pred,(compare(i),True)],[],i+1,"false",diff)
        pred.append((compare(i),False))
    yield (0,pred,[],2,111,0)


def check(two=False):
    shift=41 if two else 0
    home=HERE/"pairs" if two else HERE
    code=parse((home/"single_after.casm").read_text())
    nxt=dict(zip(code,list(code)[1:]))
    owners={pc:[] for pc in code}
    cases=list(two_paths() if two else paths())
    for case in cases:
        for pc in State(shift=shift).run(code,nxt,case):
            owners[pc].append(case)
    require(all(owners.values()))
    attempts=0
    missed=[]
    for pc,op in code.items():
        for match in re.finditer(r"-?\d+",op):
            for delta in (-1,1):
                attempts+=1
                replacement=op[:match.start()]+str(int(match[0])+delta)+op[match.end():]
                try:
                    for case in owners[pc]:
                        State(shift=shift).run({**code,pc:replacement},nxt,case)
                except (KeyError,IndexError,ValueError):
                    continue
                missed.append((pc,op,replacement))
    require([pc-shift for pc,_,_ in missed]==[247,325,337],missed[:6])
    for pc,old,new in missed:
        lhs,source=re.findall(CELL,old)
        dest,alternate=re.findall(CELL,new)
        require(lhs==dest and old.replace(source,alternate)==new)
        for case in owners[pc]:
            State(shift=shift).run(code,nxt,case,(pc,source,alternate))
    print(len(code),"instructions",len(cases),"paths",attempts,"integer edits",len(missed),"error-pointer aliases")


if __name__=="__main__":
    check()
