"""Check the retained control-flow graphs including both routes to the cold loop."""
import re

import collector
from math_review import A, W, CAP, require
from program import Row, parse


def step(op,args=(),out=()):
    return Row(op,args,((None,out),))


def relocate(rows,shift):
    return [Row(r.op,r.args,tuple((shift(t) if t is not None else None,v)
                                for t,v in r.branches)) for r in rows]


def family(ty):
    return ty.split(" [storable:",1)[0]


def types_for(i,j,types):
    def lookup(kind):
        keys = [key for key,ty in types.items() if family(ty)==kind]
        require(len(keys)==1,"missing or ambiguous type "+kind)
        return f"[{keys[0]}]"
    elem,acc,felt,rc = map(lookup,(f"u{i}",f"u{j}","felt252","RangeCheck"))
    array = lookup(f"Array<{elem}>")
    snap = lookup(f"Snapshot<{array}>")
    max_term = lookup(f"Const<{felt}, {2**i-1}>")
    return elem,acc,felt,rc,snap,max_term


def expected(f,i,j,types):
    """Insert the gate in the known peeled source and relocate all six old exits.

    These are standalone sum fixtures. Fixing row positions deliberately
    makes any additional operations or entry points a new review decision.
    """
    elem,acc,felt,rc,snap,constant = types_for(i,j,types)
    old = f.rows
    require(len(old)==106 and old[47]==Row("jump",(),((24,()),)),"baseline shape")
    require(old[5].op==old[28].op==f"array_snapshot_pop_front<{elem}>","pop type")
    require(old[9]==old[32]==step(f"upcast<{elem}, {acc}>",(14,),(15,)),"width pair")
    for k in (11,34):
        add = old[k]
        require(add.op==f"u{j}_overflowing_add" and add.args==(4,3,15) and
                add.branches[0]==(None,(16,17)),"initial and checked additions")
    first,hot,exit_cast = 13,42,68
    aux = (36,37) if j==128 else ()
    reject_length = 97+len(aux)
    reject_bound = 110+len(aux)
    cold = 122+2*len(aux)
    old_exit = cold+53
    cast = "u128s_from_felt252" if j==128 else f"u{j}_try_from_felt252"
    raw = f"u{j}_to_felt252"
    align = step("branch_align")
    # The original prefix (including first checked addition) and all of
    # its exits are kept. Only success can reach these instructions.
    rows = relocate(old[:first],lambda t:old_exit+t-77)
    rows += [
        step(f"store_temp<{snap}>",(10,),(10,)),
        step(f"dup<{snap}>",(10,),(10,36)),
        step(f"array_len<{elem}>",(36,),(36,)),
        step("u32_to_felt252",(36,),(36,)),
        step(f"store_temp<{felt}>",(36,),(36,)),
        Row("u64_try_from_felt252",(16,36),((None,(16,36)),(reject_length,(16,)))),
        align,step("u64_to_felt252",(36,),(36,)),
        step(f"const_as_immediate<{constant}>",(),(37,)),
        step("felt252_mul",(36,37),(36,)),step(f"store_temp<{felt}>",(36,),(36,)),
        step(f"dup<{acc}>",(17,),(17,37)),step(raw,(37,),(37,)),
        step("felt252_add",(37,36),(36,)),step(f"store_temp<{felt}>",(36,),(36,)),
        Row(cast,(16,36),((None,(16,36)),(reject_bound,(16,*aux)))),
        align,step(f"drop<{acc}>",(36,)),
    ]
    rows += old[13:23]+[step(raw,(17,),(3,))]
    require(len(rows)==hot,"first transfer")
    # Exact body including argument identities, gas and cursor. No
    # additional reads, early returns or effects are admitted here.
    rows += relocate(old[24:34],{57:67,68:88+len(aux)}.__getitem__)
    rows += [step(raw,(15,),(15,)),step("felt252_add",(3,15),(17,)),
             step(f"rename<{rc}>",(4,),(16,))]
    rows += old[36:42]+[step(f"store_temp<{felt}>",(17,),(17,))]+old[43:46]
    rows += [step(f"rename<{felt}>",(17,),(3,)),Row("jump",(),((hot,()),)),align]
    require(len(rows)==exit_cast,"empty transfer")
    rows += [Row(cast,(4,3),((None,(4,3)),(80,(18,*aux)))),align]
    rows += old[58:68]+[align]
    discard = [step(f"drop<{acc}>",(k,)) for k in aux]
    rows += discard+[step(f"drop<{snap}>",(12,))]+old[51:57]
    rows += [align,step(f"drop<{felt}>",(3,))]+old[70:77]
    require(len(rows)==reject_length,"length fallback")
    rows += [align]+old[13:24]+[Row("jump",(),((cold,()),))]
    require(len(rows)==reject_bound,"headroom fallback")
    rows += [align]+discard+old[13:24]
    require(len(rows)==cold,"cold entry")
    rows += relocate(old[24:77],lambda t:cold+t-24)+old[77:]
    return rows,cold


def linear(f,headers):
    """Type all paths; only the expected headers can be revisited."""
    pending = [(0,dict(f.params))]
    seen = {}
    while pending:
        index,live = pending.pop()
        row = f.rows[index]
        _,_,_,args,branches = f.trace[index]
        if index in seen:
            require(index in headers and live==seen[index],"bad stack join")
            continue
        seen[index] = live.copy()
        if index in headers:
            require(live==headers[index],"extra or missing transferred resources")
        for v,(ty,_) in zip(row.args,args,strict=True):
            require(v in live and live.pop(v)==ty,"unavailable or mistyped operand")
        if row.op=="return":
            require(not live and tuple(t for t,_ in args)==f.signature[2],"bad return")
        for (target,outs),refs in zip(row.branches,branches,strict=True):
            state = live.copy()
            for v,(ty,_) in zip(outs,refs,strict=True):
                require(v not in state,"overwritten live variable")
                state[v] = ty
            pending.append((target if target is not None else index+1,state))
    require(len(seen)==len(f.rows),"orphaned instructions")


def check_graph(i,j,a,b):
    old,fs = parse(a)
    types,gs = parse(b)
    require(all(types.get(k)==v for k,v in old.items()),"type mismatch")
    require(list(fs)==list(gs) and all(fs[k].signature==gs[k].signature for k in fs),
            "ABI changed")
    require([k for k in fs if fs[k].rows!=gs[k].rows]==["F1"],"changed surrounding code")
    f,g = fs["F1"],gs["F1"]
    rows,cold = expected(f,i,j,types)
    require(rows==g.rows,"changed Sierra body or edge")
    require(0<len(rows)-len(f.rows)<=collector.BUDGET,"budget")
    linear(f,{24:dict(f.params)})
    [felt] = [k for k,v in types.items() if family(v)=="felt252"]
    linear(g,{42:{**dict(g.params),3:felt},cold:dict(g.params)})
    return f,g,cold


def verify_hints(p,text):
    def ref(off):
        return "CellRef { register: AP, offset: "+str(off)+" }"
    def deref(off):
        return "Deref("+ref(off)+")"
    def imm(v):
        return "Immediate(BigIntAsHex { value: "+str(v)+" })"
    def hint(kind,**kwargs):
        return "Core(Core("+kind+" { "+", ".join(k+": "+v for k,v in kwargs.items())+" }))"
    want = {}
    for pc,(_,t,off) in p.cast.items():
        if t==W:
            lhs = deref(off)
            want[pc+2] = hint("DivMod",lhs=deref(off-1),rhs=imm(W),quotient=ref(3),remainder=ref(4))
        else:
            lhs = "BinOp(BinOpOperand { op: Add, a: "+ref(off)+", b: "+imm(0)+" })"
            want[pc+4] = hint("LinearSplit",value=deref(-1),scalar=imm(A),max_x=imm(W-2),
                              x=ref(0),y=ref(1))
        want[pc] = hint("TestLessThan",lhs=lhs,rhs=imm(t),dst=ref(0))
    want[p.header] = hint("TestLessThanOrEqual",lhs=imm(p.charge),rhs=deref(-4),dst=ref(0))
    entries = re.findall(r"\((\d+), \[(.*?)\]\)",text)
    observed = [(int(pc),v) for pc,v in entries if p.start<=int(pc)<p.stop]
    require(observed==sorted(want.items()),"gate or comparison hints changed")


def compare_words(p,f,a,b,cold):
    g = p.fn
    def interval(raw,fn,k,n):
        return raw["words"][fn.trace[k][1]:fn.trace[k+n-1][2]]
    require(interval(a,f,24,53)==interval(b,g,cold,53),"checked fallback code changed")
    require(g.trace[11][4][0][1][1]==["[ap + -1]"],"first sum location")
    require(g.trace[13][3][0][1]==["[fp + -5] + 1","[fp + -4]"],"tail references")
    require(g.trace[15][4][0][0][1]==["[ap + -1] - [ap + -2]"],"changed length")
    require(g.trace[16][3][0][1]==g.trace[16][4][0][0][1],"inexact widening")
    require(g.trace[68][4][0][1][1]==["[ap + -5]" if p.t==W else "[ap + -6]"],
            "final cast source")
    # Compare the original prefix including the checked addition.
    # Only gas constants and the displacements to the original exits move.
    for k in range(13):
        left = interval(a,f,k,1)
        right = interval(b,g,k,1)
        if k in (1,5,11):
            disp = {1:6,5:4,11:7}[k]
            for words,fn in [(left,f),(right,g)]:
                dst = fn.rows[k].branches[1][0]
                require(fn.trace[k][1]+disp-1+words[disp]==fn.trace[dst][1],"bad original exit")
                words[disp] = 0
            if k==1:
                require(left[8]==(1540 if p.t==W else 1640) and right[8]==3890,
                        "meter changes need review")
                for words in (left,right):
                    require(words[3]+words[8]==W,"meter equation")
                    words[3] = words[8] = 0
        require(left==right,"unexpected original prefix changes")
    verify_hints(p,b["hints"])
