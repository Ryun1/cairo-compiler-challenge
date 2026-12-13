"""Symbolic ABI, failure and recursion checks for one emitted iteration.

The shift (verified separately by word.py) and padded-word pop have
fixed AP effects. The visible-word helper calls padded_word as an
abstract function. Unlike a source-only comparison, this checks the
actual loop argument positions and both completion continuations.
"""
from collections import Counter
from copy import deepcopy
import re
import sys
from boundary import HOME
import word
sys.path.insert(0,str(HOME.parents[1]/"serde"))
from replay import Path, CELL, const,var,plus,require

H=2**128
B=2**248
ZERO,ONE=const(0),const(1)
R,G,A,Z,C,D,T,S,K,U,V,HIGH,LOW,NEXT,PS,PE,X,Y,I=map(var,
    "rc gas target end source stop tail scale carry sourceWord targetWord high low nextRC panicStart panicEnd x y index".split())
LOOP,POP,CHECK,SHIFT,PANIC,PAD=2669,2574,2373,2591,1774,2421
INPUT={LOOP:(R,G,A,Z,C,D,T,S,K), POP:(C,D,T), CHECK:(R,X,Y,I)}
OUTPUT={LOOP:11,POP:4,CHECK:4}
R1=plus(R,ONE)
R2,BAD,VALUE,RESULT=map(var,"paddedRC failed padding result".split())
POP_RESULT=tuple(map(var,("sourceNext","stopNext","tailNext","sourceWord")))
CALLS={
    # PC: argument count, frame + AP increment, visible results
    SHIFT:(3,25,(NEXT,HIGH,LOW)),
    POP:(3,7,POP_RESULT),
    PANIC:(0,None,(PS,PE)),
    PAD:(3,52,(R2,BAD,VALUE,RESULT)),
}
REGIONS=((CHECK,PAD-1),(POP,SHIFT-1),(LOOP,2768))


def select(casm):
    return {i:s for i,s in word.code(casm).items() if any(a<=i<=b for a,b in REGIONS)}


def walk(code):
    nxt=dict(zip(code,list(code)[1:]))
    seen=set()
    rows=[]
    for entry,inputs in INPUT.items():
        initial=inputs+(var("fp"),var("pc"))
        pending=[Path(pc=entry,memory=dict(enumerate(initial,-len(initial))))]
        while pending:
            s=pending.pop()
            while True:
                pc=s.pc
                require(pc in code and pc not in s.seen)
                seen.add(pc)
                s.seen.add(pc)
                op=code[pc]
                inc=int(op.endswith(", ap++"))
                op=op.removesuffix(", ap++")
                s.pc=nxt.get(pc)
                if op=="ret":
                    require(not inc)
                    values=tuple(s.memory[j] for j in range(s.ap-OUTPUT[entry],s.ap))
                    rows.append((entry,*s.condition,("ret",s.ap,*values)))
                    break
                if m:=re.fullmatch(r"ap \+= (\d+)",op):
                    require(not inc)
                    s.ap+=int(m[1])
                    continue
                if m:=re.fullmatch(r"call rel (-?\d+)",op):
                    callee=pc+int(m[1])
                    require(not inc)
                    if callee==LOOP:
                        require(code[s.pc]=="ret" and s.pc not in seen)
                        args=tuple(s.memory[j] for j in range(s.ap-9,s.ap))
                        rows.append((entry,*s.condition,("recurse",s.ap,*args)))
                        seen.add(s.pc)
                        break
                    n,step,out=CALLS[callee]
                    args=tuple(s.memory[j] for j in range(s.ap-n,s.ap))
                    s.condition.append(("call",callee,*args))
                    if step is None:
                        # Relative to the returned panic array.
                        s.memory={i:t for i,t in s.memory.items() if i<0}
                        s.ap=len(out)
                    else:
                        s.ap+=step
                    s.memory.update(enumerate(out,s.ap-len(out)))
                    continue
                if m:=re.fullmatch(rf"jmp rel (-?\d+)(?: if ({CELL}) != 0)?",op):
                    taken=pc+int(m[1])
                    if m[2]:
                        branch=deepcopy(s)
                        branch.pc=taken
                        if pc==LOOP:
                            # Free meter witness. Both RC constraints replayed.
                            require(inc and m[2]=="[ap + 0]" and s.ap not in s.memory)
                        else:
                            value=s.load(m[2])
                            s.condition.append(("zero",value))
                            branch.condition.append(("nonzero",value))
                        branch.ap+=inc
                        pending.append(branch)
                    else:
                        s.pc=taken
                    s.ap+=inc
                    continue
                if m:=re.fullmatch(rf"({CELL}) = \[({CELL}) \+ (\d+)\]",op):
                    ptr=plus(s.load(m[2]),const(m[3]))
                    if ptr in (C,A):
                        s.condition.append(("read",ptr))
                        s.put(m[1],U if ptr==C else V)
                    else:
                        s.condition.append(("range_check",ptr,s.load(m[1])))
                else:
                    require(s.equation(op))
                s.ap+=inc
    require(set(code)==seen)
    return Counter(rows)


def expected():
    def diff(x,y):
        return plus(x,y,-1)
    def zero(x):
        return ("zero",x)
    def nz(x):
        return ("nonzero",x)
    def add(x,n):
        return plus(x,const(n))
    current=add(G,-7490)
    nextA=plus(A,ONE)
    sufficient=(LOOP,("range_check",R,current))
    ready=(*sufficient,nz(diff(Z,A)),("call",POP,C,D,T),("call",SHIFT,R1,U,S),("read",A))
    delta=diff(plus(K,HIGH),V)
    check=(CHECK,nz(I),("call",PAD,R,diff(add(X,B),Y),diff(const(31),I)))
    return Counter([
        (POP,zero(diff(D,C)),("ret",5,C,D,ZERO,T)),
        (POP,nz(diff(D,C)),("read",C),("ret",5,plus(C,ONE),D,T,U)),
        (CHECK,zero(I),zero(diff(X,Y)),("ret",61,R,ZERO,ZERO,ONE)),
        (CHECK,zero(I),nz(diff(X,Y)),("ret",61,R,ZERO,ZERO,ZERO)),
        (*check,nz(BAD),("ret",61,R2,ONE,VALUE,RESULT)),
        (*check,zero(BAD),zero(RESULT),("ret",61,R2,ZERO,ZERO,ONE)),
        (*check,zero(BAD),nz(RESULT),("ret",61,R2,ZERO,ZERO,ZERO)),
        (LOOP,("range_check",R,add(G,H-7490)),("call",PANIC),
         ("ret",13,R1,G,ONE,ZERO,ZERO,ZERO,ZERO,ZERO,ZERO,PS,PE)),
        (*sufficient,zero(diff(Z,A)),("ret",14,R1,add(current,8190),ZERO,A,Z,C,D,T,K,ZERO,ZERO)),
        (*ready,zero(delta),("recurse",53,NEXT,current,nextA,Z,*POP_RESULT[:3],S,LOW)),
        (*ready,nz(delta),("ret",55,NEXT,add(current,2470),ZERO,nextA,Z,*POP_RESULT[:3],K,ONE,ZERO)),
    ])


def replay():
    casm=(HOME/"stream.casm").read_text()
    code=select(casm)
    actual=walk(code)
    oracle=expected()
    if actual!=oracle:
        print(next(iter(actual-oracle),None))
        print(next(iter(oracle-actual),None))
    require(actual==oracle)
    print("Iteration",len(code),"instructions",len(actual),"paths")
    refused=changed=0
    for pc,op in code.items():
        for m in re.finditer(r"-?\d+",op):
            for delta in (-1,1):
                new=op[:m.start()]+str(int(m[0])+delta)+op[m.end():]
                try:
                    result=walk({**code,pc:new})
                except (ValueError,KeyError):
                    refused+=1
                    continue
                require(result!=oracle,pc,new)
                changed+=1
    print("Iteration mutations",refused,"rejected",changed,"changed")


if __name__=="__main__":
    replay()
