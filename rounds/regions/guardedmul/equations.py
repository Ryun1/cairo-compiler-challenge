"""Decode arithmetic windows to AP-positioned field equations.

A symbolic AP position is an integer relative to window entry.
FP cells and range-check cells have distinct address constructors.
Branch masks enumerate all possible condition values, including
untrusted hint flags. This is an independent host check, not a VM.
"""
from itertools import product
from fixtures import R,K
from dynamic_window import P,reference,pointer,require

def fp(n):
    return ("fp",n)

def rc(n):
    return ("rc",n)

def imm(n):
    return ("i",n)

def loc(ref,a):
    return fp(ref.off) if ref.fp else ref.off+a

def plus(x,y):
    return ("+",x,y)

def times(x,y):
    return ("*",x,y)


def run(words,start,end,ptr,bits=()):
    # Each path has forward-only jumps and one AP origin.
    i=start
    a=0
    trace=[]
    seen=set()
    flags=list(bits)
    while i<end:
        w=words[i]
        f=w>>48
        b,c,d=tuple(((w>>(16*j))&65535)-32768 for j in range(3))
        target=fp(b) if f&1 else a+b
        left=fp(c) if f&2 else a+c
        nxt=i+1
        if f&4:
            require(nxt<end and d==1,"truncated immediate")
            immediate=words[nxt]
            nxt+=1
        seen.update(range(i,nxt))
        if f==0x407:
            require((b,c)==(-1,-1) and immediate<10000,"AP adjustment")
            a+=immediate
        elif f==0x107:
            require((b,c)==(-1,-1) and i+immediate>=nxt,"jump displacement")
            nxt=i+immediate
        elif f in (0x206,0xa06):
            require(c==-1 and i+immediate>=nxt and flags,"conditional")
            taken=flags.pop(0)
            trace.append(("nonzero",target,taken))
            if taken:
                nxt=i+immediate
        else:
            require(f&0x4000 and f&~0x487f==0,"unknown instruction")
            mode=f&28
            if mode==0:
                require(left==ptr,"unexpected indirect access")
                right=rc(d)
            elif mode==4:
                right=imm(immediate)
            elif mode==8:
                right=fp(d)
            else:
                require(mode==16,"op1 source")
                right=a+d
            op=f&96
            if not op:
                if mode:
                    require(left==fp(-1),"unused op0")
                expr=right
            elif op==32:
                expr=plus(left,right)
            else:
                require(op==64,"result operation")
                expr=times(left,right)
            trace.append((target,expr))
        if f&2048:
            a+=1
        i=nxt
    require(i==end and not flags,"path endpoint")
    return trace,a,seen


def cell(data,a):
    [s]=data["cells"]
    return loc(reference(s),a)


def cells(data,a):
    return [loc(reference(s),a) for s in data["cells"]]


def verify_row(row):
    [out]=row["branches"]
    require(out["tracks"] and out["target"]==row["stmt"]+1,"fallthrough")
    return out


def checks(row,n):
    out=verify_row(row)
    [x]=row["inputs"][0]["cells"]
    [y]=out["refs"][0]["cells"]
    p,i=pointer(x)
    post,j=pointer(y)
    require(p==post.move(-out["ap"]) and i+n==j,"range check advance")
    return loc(p,0),i


def hint_cell(x,a):
    # Hint positions are relative to AP at the instruction, before the AP step.
    if set(x)=={"Immediate"}:
        return imm(int(x["Immediate"],16))
    if set(x)=={"Deref"}:
        x=x["Deref"]
    require(set(x)=={"offset","register"} and x["register"] in ("AP","FP"),"hint cell")
    return fp(x["offset"]) if x["register"]=="FP" else x["offset"]+a


def hints(table,start,end,want):
    data={pos-start:items for pos,items in table if start<=pos<end}
    require(set(data)==set(want),"hint slots")
    for delta,(a,kind,fields) in want.items():
        [entry]=data[delta]
        require(set(entry)=={kind},"hint kind")
        actual={name:hint_cell(x,a) for name,x in entry[kind].items()}
        require(actual==fields,"hint references")


def guarantee(row,words,table):
    out=verify_row(row)
    require(out["ap"]==15,"guarantee AP")
    ptr,i=checks(row,9)
    _,token=row["inputs"]
    require(token["ty"]=="U128MulGuarantee","typed obligation")
    x,y,hi,lo=cells(token,0)
    start,end=row["pc"],row["end"]
    path,a,seen=run(words,start,end,ptr)
    # Exact three split equations. Slots 0/1 hold x0/x1, slots
    # 6/7 upper and digit, and slot 11 holds the final carry.
    expected=[
        (2,plus(0,imm(R-K))),(2,rc(i)),(0,rc(i+1)),(1,rc(i+2)),
        (3,times(1,imm(K))),(x,plus(3,0)),
        (4,times(0,y)),(5,times(1,y)),
        (8,plus(7,imm(R-K))),(8,rc(i+3)),(7,rc(i+4)),(6,rc(i+5)),
        (9,times(6,imm(K))),(5,plus(9,7)),
        (10,times(7,imm(K))),(14,plus(4,10)),(12,plus(11,imm(R-2*K))),
        (12,rc(i+6)),(11,rc(i+7)),(lo,rc(i+8)),(13,times(11,imm(R))),
        (14,plus(13,lo)),(hi,plus(6,11))]
    require(path==expected and a==15 and seen==set(range(start,end)),"guarantee equations")
    hints(table,start,end,{
        0:(0,"DivMod",dict(lhs=x,rhs=imm(K),quotient=1,remainder=0)),
        10:(6,"DivMod",dict(lhs=5,rhs=imm(K),quotient=6,remainder=7)),
        21:(12,"DivMod",dict(lhs=14,rhs=imm(R),quotient=11,remainder=lo))})


def quotient(row,words,table):
    out=verify_row(row)
    require(out["ap"]==19,"division AP")
    ptr,i=checks(row,6)
    _,x,y=row["inputs"]
    n0,n1=cells(x,0)
    d,e=cells(y,0)
    _,q,r,token=out["refs"]
    require(cells(q,19)==[0,1] and cells(r,19)==[2,3],"result layout")
    require(cells(token,19)==[0,d,8,7],"low product guarantee")
    start,end=row["pc"],row["end"]
    all_seen=set()
    for high,upper,swap in product((False,True),repeat=3):
        path,a,seen=run(words,start,end,ptr,(high,upper,swap))
        all_seen|=seen
        expected=[(j,rc(i+j)) for j in range(4)]
        expected.extend([(e,plus(4,3)),("nonzero",4,high)])
        if high:
            expected.append((4,rc(i+4)))
        else:
            expected.extend([(d,plus(5,2)),(5,plus(6,imm(1))),(6,rc(i+4))])
        expected.extend([(9,plus(7,2)),(9,plus(10,n0)),(10,times(11,imm(R))),
                         (11,times(11,11)),("nonzero",1,upper)])
        if upper:
            expected.append((e,imm(0)))
        first,second=(1,d) if upper else (0,e)
        x,y=(first,second) if swap else (second,first)
        expected.extend([("nonzero",14,swap),(12,x),(13,y),(15,plus(12,imm(R-K))),
                         (15,rc(i+5)),(16,times(12,13)),(17,plus(11,8)),
                         (18,plus(17,3)),(n1,plus(18,16))])
        require(a==19 and path==expected,"division equations")
    require(all_seen==set(range(start,end)),"division coverage")
    hints(table,start,end,{
        0:(0,"Uint256DivMod",dict(dividend0=n0,dividend1=n1,divisor0=d,divisor1=e,
                                    quotient0=0,quotient1=1,remainder0=2,remainder1=3)),
        16:(7,"WideMul128",dict(lhs=0,rhs=d,low=7,high=8)),
        23:(12,"TestLessThan",dict(lhs=0,rhs=e,dst=14)),
        35:(13,"TestLessThan",dict(lhs=1,rhs=d,dst=14))})
