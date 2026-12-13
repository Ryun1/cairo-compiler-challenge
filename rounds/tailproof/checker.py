"""Bind complete Sierra row lists, register bindings and raw code to Lean."""
import re

from program import require, compare, match


def vector(items):
    return "["+",".join(items)+"]"


def record(*items):
    return "⟨"+",".join(map(str,items))+"⟩"


def statement(f,row,atoms):
    op = {"disable_ap_tracking":".disable","withdraw_gas":".meter","jump":".jump",
          "return":".ret",f.recurse:".recur"}.get(row.op)
    if op is None:
        param = re.fullmatch(r"(rename|store_temp)<\[(\d+)\]>",row.op)
        if param:
            op = (".rename " if param[1]=="rename" else ".store ")+param[2]
        else:
            op = ".other "+str(atoms.setdefault(row.op,len(atoms)))
    return record(op,list(row.args),vector(record("none" if d is None else "some "+str(d),
                                                 list(vs)) for d,vs in row.branches))


def active(f, i, pc):
    """Check one linearized branch tree. The single back edge must close exactly."""
    stack = [(0,dict(f.params),-1,0,False)]
    seen,refunds = set(),{}
    gas = f.params[1][1]
    while stack:
        idx,live,meter,refund,paid = stack.pop()
        require(idx not in seen,"unexpected control join")
        seen.add(idx)
        row = f.rows[idx]
        _,start,end,args,branches = f.trace[idx]
        if idx in (i,pc) and row.op!=f.recurse:
            require(live==dict(f.params),"live resources at header")
        for v,(ty,_) in zip(row.args,args,strict=True):
            require(v in live and live.pop(v)==ty,"unavailable or mistyped operand")
        if row.op==f.recurse:
            require(not live,"extra live resource at transfer")
        gas_use = any(ty==gas for ty,_ in args+sum(branches,[]))
        if gas_use:
            require(row.op in {"return","withdraw_gas","redeposit_gas",f.recurse,
                               f"store_temp<[{gas}]>",f"rename<[{gas}]>"},
                    "observable or unknown gas consumer")
        if row.op=="return":
            require(not live and tuple(t for t,_ in args)==f.signature[2],"return mismatch")
            if f.rows[idx-1].op==f.recurse:
                continue
            require(f.rows[idx-1].op==f"store_temp<[{f.signature[2][-1]}]>","result")
            tag = f.trace[idx-1][3][0][1][0]
            require(tag in ("0","1"),"nonliteral result")
            if tag=="0":
                require(paid and refund>0 and meter not in refunds,"missing exit refund")
                refunds[meter] = refund
            else:
                require(refund==0,"unexpected panic refund")
            continue
        if row.op=="redeposit_gas":
            require(paid and refund==0 and start==end,"unexpected redeposit")
            orig = args[0][1][0]
            dest = branches[0][0][1][0]
            if orig!=dest:
                refund = int(match(re.escape(orig)+r" \+ (\d+)",dest)[0])
        if row.op==f.recurse or row.op=="jump":
            require(paid and refund==0,"metered transfer expected")
        for j,((target,outputs),refs) in enumerate(zip(row.branches,branches,strict=True)):
            after = live.copy()
            for name,(ty,_) in zip(outputs,refs,strict=True):
                require(name not in after,"linear overwrite")
                after[name] = ty
            dest = target if target is not None else idx+1
            if dest <= idx:
                require(row.op=="jump" and dest==i and after==dict(f.params),"bad back edge")
                continue
            if row.op=="withdraw_gas":
                require((meter<0 or paid) and refund==0,"nonlinear gas path")
                stack.append((dest,after,idx,0,j==0))
            else:
                stack.append((dest,after,meter,refund,paid))
    require(len(seen)==len(f.rows),"unreachable statement")
    return refunds


def binding(f, start, types):
    input_slots,output_slots,starts,ends = [],[],[],[]
    def slots(cells):
        return [int(match(r"\[ap \+ (-?\d+)\]",c)[0]) for c in cells]
    for j,ty in enumerate(types):
        _,s,e,args,ret = f.trace[start+j]
        require(f.rows[start+j].op==f"rename<[{ty}]>","typed rename")
        require(args==ret[0] and len(args)==1 and args[0][0]==ty,"changing reference")
        starts.append(s)
        ends.append(e)
        input_slots.extend(slots(args[0][1]))
        output_slots.extend(slots(ret[0][0][1]))
    return record(input_slots,output_slots,starts,ends)


def meter(f,idx,program,refund):
    row = f.rows[idx]
    rc,g = f.params[:2]
    require(row.op=="withdraw_gas" and row.args==(rc[0],g[0]),"meter operands")
    _,s,e,args,results = f.trace[idx]
    failure = row.branches[1][0]
    require(row.branches[0][0] is None and failure is not None,"meter targets")
    width = sum(program["sizes"][str(ty)] for _,ty in f.params)
    base,off = ("fp",-width-2) if idx==1 else ("ap",-width)
    pointer = f"[{base} + {off}]"
    budget = f"[{base} + {off+1}]"
    require(args==[[rc[1],[pointer]],[g[1],[budget]]],"meter inputs")
    post_rc = f"[{base} + {off if idx==1 else off-2}] + 1"
    post_g = f"[{base} + {off+1 if idx==1 else off-1}]"
    require(results==[[[rc[1],[post_rc]],[g[1],[gas]]]
                      for gas in ("[ap + -1]",post_g)],"meter outputs")
    words = program["words"][s:e]
    hint = ("("+str(s)+", [Core(Core(TestLessThanOrEqual { lhs: Immediate(BigIntAsHex { value: "
            +str(words[8])+" }), rhs: Deref(CellRef { register: "+base.upper()+", offset: "
            +str(off+1)+" }), dst: CellRef { register: AP, offset: 0 } }))])")
    require(program["hints"].count(hint)==1,"unexpected metering hint")
    return record(s,f.trace[failure][1],words[8],refund,words)


def inputs(a,b):
    types,changes = compare(a,b)
    require(len(changes)==1,"expected one transformation")
    f,g = changes[0]
    require(types[f.params[0][1]].startswith("RangeCheck ") and
            types[f.params[1][1]].startswith("GasBuiltin "),"unrecognized ABI")
    [idx] = [i for i,r in enumerate(f.rows) if r.op==f.recurse]
    call = f.rows[idx]
    atom = {}
    moves = []
    for (dest,ty),src in zip(f.params,call.args,strict=True):
        moves.append(record(src,dest,ty,a["sizes"][str(ty)]))
    left = vector(statement(f,r,atom) for r in f.rows)
    right = vector(statement(g,r,atom) for r in g.rows)
    plan = record(vector(moves),list(f.params),list(call.branches[0][1]),idx,left,right)
    n = len(moves)
    header = idx+n
    jump = header+idx-1+n
    expected_types = [ty for _,ty in f.params]
    _,cs,ce,args,outputs = f.trace[idx]
    require([t for t,_ in args]==expected_types,"call argument types")
    slots = [cell for _,cells in args for cell in cells]
    require(slots==[f"[ap + {off}]" for off in range(-len(slots),0)],"unstaged call")
    require(outputs[0]==f.trace[idx+1][3],"nonidentity return")
    require(ce==f.trace[idx+1][1],"call boundary")
    _,bs,be,_,_ = g.trace[jump]
    require(f.trace[0][1]==f.trace[1][1] and g.trace[0][1]==g.trace[1][1],"new entry code")
    encoded = record(f.trace[0][1],cs,a["words"][cs:f.trace[idx+1][2]],g.trace[0][1],
                     g.trace[header][1],binding(g,idx,expected_types),
                     bs,b["words"][bs:be],binding(g,jump-n,expected_types))
    old = active(f,idx,-1)
    new = active(g,header,jump)
    require(set(old)=={1} and set(new)=={1,header},"unexpected exits")
    prices = record(meter(f,1,a,old[1]),meter(g,1,b,new[1]),meter(g,header,b,new[header]))
    return plan,encoded,prices
