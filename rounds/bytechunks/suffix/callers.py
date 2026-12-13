"""Replay the dispatch and both new helpers in stream_candidate.casm.

Calls are modular. The baseline short-word builder, Span<bytes31> loop
and panic constructor are opaque, with distinct symbolic results per
call. We check their arguments and both success and panic continuations.
The mismatch in offsets ends at the old iterator fallback entry.
"""
from collections import Counter
from copy import deepcopy
import re
import sys
from suite import HOME
sys.path.insert(0,str(HOME.parent.parent/"serde"))
from replay import Path as State, CELL, const, var, plus, require

H=2**128
N=2**32
ZERO=const(0)
ONE=const(1)
RC,GAS,A,B,K,X,P,C,D,L,Y,Q,FIRST,SECOND=map(var,
    "rc gas a b k x p c d l y q first second".split())
VIEWS=(A,B,K,X,P,C,D,L,Y,Q)
SPANS=(A,B,C,D)
SHIFTED=(plus(A,ONE),B,plus(C,ONE),D)
FINAL,SHIFT,DISPATCH=1970,2059,1172
LOOP,SHORT,PANIC=1873,546,2734
FALLBACK=1314
ARGS={DISPATCH:VIEWS,SHIFT:VIEWS+(K,),FINAL:SPANS+(X,Y,P)}
FRAMES={LOOP:6,SHORT:3,PANIC:0,FINAL:9,SHIFT:13}
SLOTS={LOOP:8,SHORT:4,PANIC:2,FINAL:5,SHIFT:5}
INTERVALS=((1172,1313),(1576,1594),(1970,2253))
WITNESSES=(1177,1179,1200,1202,2180)


def diff(a,b):
    return plus(a,b,-1)


def output(pc,n):
    return tuple(var(f"{pc}.{n}.{i}") for i in range(SLOTS[pc]))


def observed(casm):
    code={}
    for line in re.sub(r"%\{.*?%\}\n","",casm,flags=re.S).splitlines():
        op,address=line.rsplit("; // ",1)
        i=int(address)
        require(not code or i>next(reversed(code)))
        code[i]=op
    require(code[497]=="call rel 675" and code[499]=="ret")
    require(code[PANIC]=="[ap + 0] = 29721761890975875353235833581453094220424382983267374, ap++")
    return {i:s for i,s in code.items() if any(a<=i<=b for a,b in INTERVALS)}


# Pin the observed frame sizes of the direct return paths. Other paths
# cross a call with unknown AP change and are checked relative to its
# returned cells. The two false exits at 1255 share one 24-cell layout.
DIRECT={1255:{24},1594:{22,28},2044:{121},2051:{115},2058:{60},2166:{122},
        2173:{67},2224:{120},2239:{9,119,120,123,124,128},2246:{118},2253:{63}}


def decode(code):
    direct={}
    nxt=dict(zip(code,list(code)[1:]))
    nxt[1313]=FALLBACK
    results=[]
    visited=set()
    for entry,inputs in ARGS.items():
        frame=(RC,GAS,*inputs,var("fp"),var("pc"))
        pending=[State(pc=entry,memory=dict(enumerate(frame,-len(frame))))]
        while pending:
            s=pending.pop()
            while True:
                pc=s.pc
                if pc==FALLBACK:
                    results.append((entry,*s.condition,("byte_fallback",)))
                    break
                require(pc not in s.seen and pc in code,pc)
                visited.add(pc)
                s.seen.add(pc)
                op=code[pc]
                inc=int(op.endswith(", ap++"))
                op=op.removesuffix(", ap++")
                s.pc=nxt.get(pc)
                if op=="ret":
                    require(not inc)
                    if pc in DIRECT:
                        direct.setdefault(pc,set()).add(s.ap)
                    ret=tuple(s.memory[i] for i in range(s.ap-5,s.ap))
                    results.append((entry,*s.condition,("ret",*ret)))
                    break
                if m:=re.fullmatch(r"ap \+= (\d+)",op):
                    require(not inc)
                    s.ap+=int(m[1])
                    continue
                if m:=re.fullmatch(r"call rel (-?\d+)",op):
                    target=pc+int(m[1])
                    require(not inc and target in FRAMES)
                    args=tuple(s.memory[i] for i in range(s.ap-FRAMES[target],s.ap))
                    s.condition.append(("call",target,*args))
                    out=output(target,len(s.calls))
                    s.calls.append(target)
                    if target in (SHORT,PANIC):
                        # Frame and AP increment of the common short-word
                        # and panic callees. No private callee cells visible.
                        s.ap+={SHORT:52,PANIC:8}[target]
                    else:
                        # Unknown AP changes clobber all prior AP references.
                        s.memory={i:t for i,t in s.memory.items() if i<0}
                        s.ap=len(out)
                    s.memory.update(enumerate(out,s.ap-len(out)))
                    continue
                if m:=re.fullmatch(rf"jmp rel (-?\d+)(?: if ({CELL}) != 0)?",op):
                    taken=pc+int(m[1])
                    if m[2]:
                        branch=deepcopy(s)
                        branch.pc=taken
                        if pc in WITNESSES:
                            require(inc and m[2]=="[ap + 0]" and s.ap not in s.memory)
                        else:
                            t=s.load(m[2])
                            s.condition.append(("zero",t))
                            branch.condition.append(("nonzero",t))
                        branch.ap+=inc
                        pending.append(branch)
                    else:
                        s.pc=taken
                    s.ap+=inc
                    continue
                if m:=re.fullmatch(rf"({CELL}) = \[({CELL}) \+ (\d+)\]",op):
                    ptr=plus(s.load(m[2]),const(m[3]))
                    if ptr in (A,C):
                        s.condition.append(("read",ptr))
                        s.put(m[1],FIRST if ptr==A else SECOND)
                    else:
                        s.condition.append(("range_check",ptr,s.load(m[1])))
                elif m:=re.fullmatch(rf"({CELL}) = ({CELL}) \* (-?\d+)",op):
                    s.put(m[1],plus(ZERO,s.load(m[2]),int(m[3])))
                else:
                    require(s.equation(op))
                s.ap+=inc
    require(set(code)==visited,set(code)-visited)
    require(direct==DIRECT)
    return Counter(results)


def expected():
    rows=[]
    def call(target,*args):
        return ("call",target,*args)
    def z(t):
        return ("zero",t)
    def nz(t):
        return ("nonzero",t)
    def rc(i,x):
        return ("range_check",plus(RC,const(i)),x)
    def gas(n):
        return plus(GAS,const(n))
    def done(path,r,g,b):
        rows.append((*path,("ret",r,g,ZERO,ZERO,b)))
    def panic(path,r,g,a,b):
        rows.append((*path,("ret",r,g,ONE,a,b)))
    def tail(path,target,*args):
        i=sum(t[0]=="call" for t in path[1:])
        rows.append((*path,call(target,*args),("ret",*output(target,i))))
    def loop(path,r,spans,refund):
        i=sum(t[0]=="call" for t in path[1:])
        r1,g1,tag,_,_,x,y,res=output(LOOP,i)
        p=(*path,call(LOOP,r,GAS,*spans))
        done((*p,z(tag)),r1,plus(g1,const(refund)),res)
        panic((*p,nz(tag)),r1,g1,y,res)

    # Both lengths are checked before the offset or raw remainder tests.
    left,right=diff(B,A),diff(D,C)
    m=diff(plus(P,left,31),K)
    n=diff(plus(Q,right,31),L)
    path=(DISPATCH,)
    for i,length,refund in ((0,m,39960),(2,n,38920)):
        for bad in (plus(length,const(H)),diff(length,const(N))):
            panic((*path,rc(i,bad),call(PANIC)),plus(RC,const(i+1)),gas(refund),
                  *output(PANIC,0))
        path=(*path,rc(i,length),rc(i+1,plus(length,const(H-N))))
    r=plus(RC,const(4))
    done((*path,nz(diff(m,n))),r,gas(39600),ZERO)
    path=(*path,z(diff(m,n)))
    rows.append((*path,nz(diff(K,L)),("byte_fallback",)))
    path=(*path,z(diff(K,L)))
    tail((*path,nz(K)),SHIFT,r,GAS,*VIEWS,K)
    tail((*path,z(K),nz(diff(X,Y))),FINAL,r,gas(18540),*SPANS,X,Y,P)
    path=(*path,z(K),z(diff(X,Y)))
    done((*path,nz(diff(left,right))),r,gas(38850),ZERO)
    loop((*path,z(diff(left,right))),r,SPANS,35780)

    # Every suffix comparison, including both possible short_word panics.
    def suffix(path,r,u,v,k,refund_head,refund_tail,read=False):
        r1,t1,h1,l1=output(SHORT,0)
        r2,t2,h2,l2=output(SHORT,1)
        if read:
            path=(*path,("read",A))
        path=(*path,call(SHORT,r,u,k))
        panic((*path,nz(t1)),r1,GAS,h1,l1)
        path=(*path,z(t1))
        if read:
            path=(*path,("read",C))
        path=(*path,call(SHORT,r1,v,k))
        panic((*path,nz(t2)),r2,GAS,h2,l2)
        path=(*path,z(t2))
        done((*path,nz(diff(h1,h2))),r2,gas(refund_head),ZERO)
        path=(*path,z(diff(h1,h2)))
        done((*path,nz(diff(l1,l2))),r2,gas(refund_tail),ZERO)
        return (*path,z(diff(l1,l2))),r2

    path,r=suffix((FINAL,),RC,X,Y,P,3530,3240)
    done((*path,nz(diff(left,right))),r,gas(2970),ZERO)
    loop((*path,z(diff(left,right))),r,SPANS,0)

    # Empty full span: compare only the visible tail, after checked sub.
    k=diff(P,K)
    r=plus(RC,ONE)
    done((SHIFT,z(left),rc(0,plus(k,const(H)))),r,gas(37180),ZERO)
    path,r=suffix((SHIFT,z(left),rc(0,k)),r,X,Y,k,21340,21040)
    done(path,r,gas(21140),ONE)
    done((SHIFT,nz(left),z(right)),RC,gas(37250),ZERO)
    path,r=suffix((SHIFT,nz(left),nz(right)),RC,FIRST,SECOND,
                  diff(const(31),K),21110,20910,True)
    tail((*path,nz(diff(X,Y))),FINAL,r,GAS,*SHIFTED,X,Y,P)
    path=(*path,z(diff(X,Y)))
    length=diff(diff(B,SHIFTED[0]),diff(D,SHIFTED[2]))
    done((*path,nz(length)),r,gas(20310),ZERO)
    loop((*path,z(length)),r,SHIFTED,17240)
    return Counter(rows)


def replay():
    code=observed((HOME/"stream_candidate.casm").read_text())
    a=decode(code)
    b=expected()
    if a!=b:
        print("Mismatch",len(a-b),len(b-a))
        for err in (a-b,b-a):
            print(next(iter(err),None))
    require(a==b)
    print(len(a),"paths",len(code),"instructions")
    return code,a


def mutations():
    code,want=replay()
    different,rejected=0,0
    unchanged=[]
    for pc,op in code.items():
        for m in re.finditer(r"-?\d+",op):
            for d in (-1,1):
                changed=op[:m.start()]+str(int(m[0])+d)+op[m.end():]
                try:
                    got=decode({**code,pc:changed})
                except (ValueError,KeyError,IndexError):
                    rejected+=1
                    continue
                if got!=want:
                    different+=1
                else:
                    unchanged.append((pc,op,changed))
    print("Rejected",rejected,"altered traces",different,"same traces",len(unchanged))
    require(rejected+different==1310 and not unchanged)


if __name__=="__main__":
    mutations()
