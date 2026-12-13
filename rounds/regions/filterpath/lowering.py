"""Lift the generated loop before and after terminal copying into Tail.lean."""
import re


def capture(name,output):
    # Ignore timestamps and compiler paths, retaining the full function
    # body at the two phase boundaries. Keep attempted specializations.
    header=re.compile(r"^.*?TRACE .*? \((filter_"+name+r"::filter_"+name+r"::"+name+
                      r"::\{loop#0\}[^\n]*)\)\nAfter (LowerImplicits|PairLoopIterations):\n", re.M)
    result={}
    for match in header.finditer(output):
        fun,phase=match.groups()
        body=output[match.end():].split('\n\n\n',1)[0].strip()
        assert phase not in result.setdefault(fun,{})
        result[fun][phase]=body
    assert result
    assert all(len(p)==2 for p in result.values())
    return result


def blocks(text):
    pieces=re.split(r"\nblk([0-9]+)(?: \(root\))?:\nStatements:\n",text)
    result={}
    for number,raw in zip(pieces[1::2],pieces[2::2],strict=True):
        statements,end=raw.strip().split("End:\n")
        assert int(number) not in result
        result[int(number)]=([s.strip() for s in statements.splitlines()],end.strip())
    return pieces[0],result


VAR=re.compile(r"\bv([0-9]+)\b")


def ids(s):
    return list(map(int,VAR.findall(s)))


def normalize(text):
    return VAR.sub("v#",text)


def certificate(label,phases):
    left,old=blocks(phases["LowerImplicits"])
    right,new=blocks(phases["PairLoopIterations"])
    assert left==right and old.keys()<=new.keys()
    changed=[k for k in old if old[k]!=new[k]]
    if not changed:
        assert old==new
        return ""
    [edge]=changed
    prefix,jump=old[edge]
    match=re.fullmatch(r"Goto\(blk([0-9]+), \{(.*?)\}\)",jump)
    assert match and new[edge][0][:len(prefix)]==prefix
    join=int(match[1])
    incoming=[ids(x) for x in match[2].split(", ")]
    rename={dst:src for src,dst in incoming}
    assert len(rename)==len(incoming)>=2
    assert not set(rename)&set(rename.values())
    symbols={}
    def symbol(text):
        key=normalize(text)
        return symbols.setdefault(key,len(symbols))

    def lift(graph,key,skip=0):
        statements,end=graph[key]
        statements=statements[skip:]
        targets=set()
        outputs=[]
        body=[]
        for line in statements:
            dest,op=line.split(" <- ")
            outputs.extend(ids(dest))
            body.append(f"(.step (op {symbol(line)}) {ids(op)} {ids(dest)} ")
        if end.startswith('Return('):
            assert re.fullmatch(r"Return\(v[0-9]+(?:, v[0-9]+)*\)",end)
            tail=f"(.ret {ids(end)})"
        else:
            header,l,r,close=end.splitlines()
            assert close=="  })" and header.startswith("Match(match ")
            arms=[]
            for line in (l,r):
                pattern,target=line.split(" => blk")
                target=int(target.removesuffix(","))
                outputs.extend(ids(pattern))
                targets.add(target)
                arm,defs,extra=lift(graph,target)
                assert not extra
                arms.append((pattern,arm,defs))
            (p,a,defs_a),(q,b,defs_b)=arms
            outputs.extend(defs_a+defs_b)
            tag=symbol("\n".join((header,p,q)))
            tail=f"(.matchTwo (_guard {tag}) {ids(header)} {ids(p)} {ids(q)} {a} {b})"
        return "".join(body)+tail+")"*len(body),outputs,targets

    before,locals_a,original_targets=lift(old,join)
    after,locals_b,new_targets=lift(new,edge,len(prefix))
    assert new_targets==new.keys()-old.keys()
    assert len(original_targets)==len(new_targets)
    assert len(locals_a)==len(set(locals_a)) and len(locals_b)==len(set(locals_b))
    assert not set(rename)&set(locals_a)
    n=max(ids(phases["LowerImplicits"]))+1
    assert all(x>=n for x in locals_b)
    rename.update(zip(locals_a,locals_b,strict=True))
    mapping="".join(f"if i.val = {i} then {x} else " for i,x in sorted(rename.items()))
    return f"""
def remap_{label} (i : Fin {n}) : Nat := {mapping}i.val
theorem lifted_{label} {{V S α : Type}} (op : Nat → Op V S α)
    (_guard : Nat → Guard V S α) (env : Nat → V) (s : S) :
    run ({before} : Term (Fin {n}) V S α) (env ∘ remap_{label}) s =
    run ({after} : Term Nat V S α) env s := by
  have ok : valid remap_{label} ({before} : Term (Fin {n}) V S α) := by
    simp [valid,fresh]
    decide +kernel
  exact same remap_{label} _ ok _ _
#print axioms Tail.lifted_{label}
"""


def generate(name,dumps):
    proofs=[certificate(f"{name}_{i}",phases) for i,(_,phases) in enumerate(sorted(dumps.items()))]
    assert proofs[0]
    return "\n".join(proofs)
