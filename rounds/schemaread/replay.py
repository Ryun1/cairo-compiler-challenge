"""Symbolic execution of derived readers, including a real caller/callee boundary."""
from dataclasses import dataclass,replace
import importlib.util
import json
import sys
import z3 as z

from benchmark import HERE,cases

spec=importlib.util.spec_from_file_location('region',HERE.parent/'castregion/replay.py')
region=importlib.util.module_from_spec(spec)
spec.loader.exec_module(region)
from image import P,R,K,parse,verify

Ptr=region.Ptr
scalar=region.scalar
offset=region.offset
difference=region.difference
match=region.match
check_unsat=region.check_unsat
N=z.Int('length')
X=z.Ints('a b c d')
METHODS={'frames':'invoice','trial':'epoch'}


@dataclass
class State:
    pc:int
    ap:int
    stack:dict
    checks:tuple=()
    path:tuple=()
    rc:int=0
    reads:int=0
    fp:int=0


def evaluate(row,name,honest,fault=None):
    code=row['words'].copy()
    if fault is not None:
        code[code.index(R-256)]+=fault
    starts=row['entries']
    assert len(starts) in (1,2) and starts[0]==0
    begin,end=0,len(code)
    size=len(cases.CASES[name])
    widths=cases.WIDTHS[:size]
    assert size<=len(X) and all(t=='64' for t in cases.CASES[name])
    stack={-5:Ptr('rc',0),-4:Ptr('input',z.IntVal(0)),-3:Ptr('input',N),
           -2:Ptr('frame',0),-1:Ptr('return',0)}
    domain=[N>=0,N<P,*[z.And(v>=0,v<P) for v in X[:size]]]
    eligible=z.And(N>=size,*[X[i]<2**w for i,w in enumerate(widths)])
    good=[0,*X[:size],Ptr('input',size),Ptr('input',N)]
    bad=[1,*[0]*(size+2)]
    if fault is not None:
        domain.extend([N==size,*[v==1 for v in X[1:size]]])
    boundaries,hints=parse(row)
    active=[State(begin,0,stack)]
    exits=[]
    seen=set()
    while active:
        s=active.pop()
        pc=s.pc
        assert pc in boundaries and begin<=pc<end
        seen.add(pc)
        ap=s.ap
        w=code[pc]
        a,b,c=[((w>>k)&65535)-32768 for k in (0,16,32)]
        f=w>>48
        def fresh(i,v):
            assert i>=0 and i not in s.stack
            s.stack[i]=v
        def read(i):
            return s.stack[i]
        def require(test):
            s.checks+=(test,)
        def next_pc(width=1,inc=0):
            assert begin<=pc+width<end and width>0
            s.pc+=width
            s.ap+=inc
            active.append(s)
        def branch(test,inc):
            delta=code[pc+1]
            assert delta>1
            active.append(replace(s,stack=dict(s.stack),ap=ap+inc,pc=pc+2,path=s.path+(z.Not(test),)))
            active.append(replace(s,stack=dict(s.stack),ap=ap+inc,pc=pc+delta,path=s.path+(test,)))
        def hint_value(t):
            if isinstance(t,int):
                return z.IntVal(t)
            reg,i,k=t
            base=s.fp if reg=='fp' else ap
            return (scalar(read(base+i))+k)%P
        def witness(i,w):
            x=w if honest else z.Int(f'h_{pc}_{i}')
            if not honest:
                require(z.And(x>=0,x<P))
            fresh(ap+i,x)
        if pc in hints:
            kind,*args=hints[pc]
            if kind=='split':
                assert f==18500
                v=scalar(read(ap-1))%P
                q=z.If(v/K>R-2,R-2,v/K)
                witness(0,q)
                witness(1,v-q*K)
            else:
                assert f==2566
                l,r=map(hint_value,args)
                witness(0,z.If(l<r if kind=='<' else l<=r,1,0))
        if f==4356:
            assert (a,b,c)==(0,1,1) and pc==3 and s.fp==0
            assert starts==[0,pc+code[pc+1]]
            fresh(ap,Ptr('frame',0))
            fresh(ap+1,Ptr('return',pc+2))
            s.fp=ap+2
            next_pc(code[pc+1],2)
        elif f==8331:
            assert (a,b,c)==(-2,-1,-1)
            assert read(s.fp-2)==Ptr('frame',0)
            if s.fp:
                assert read(s.fp-1)==Ptr('return',5) and s.fp==5
                s.pc=5
                s.fp=0
                active.append(s)
                continue
            assert read(-1)==Ptr('return',0)
            assert read(ap-len(good)-1)==Ptr('rc',s.rc)
            def result(cells):
                return z.And(*[match(read(ap-len(cells)+i),v) for i,v in enumerate(cells)])
            correct=z.If(eligible,result(good),result(bad))
            # Every honest execution must be feasible and correct. No
            # feasible adversarial assignment may yield a wrong result.
            error=z.Not(z.And(*s.checks,correct)) if honest else z.And(*s.checks,z.Not(correct))
            check_unsat([*domain,*s.path,error],(name,honest,pc,len(exits)))
            exits.append(pc)
        elif f==263:
            assert (a,b,c)==(-1,-1,1)
            next_pc(code[pc+1])
        elif f in (518,2566):
            assert b==-1 and c==1
            branch(scalar(read(ap+a))%P!=0,int(f==2566))
        elif f==1031:
            assert (a,b,c)==(-1,-1,1)
            next_pc(2,code[pc+1])
        elif f in (16384,16386,16387,18432,18434):
            ptr=read(ap+b if f in (16384,18432) else s.fp+b)
            assert isinstance(ptr,Ptr)
            if ptr.segment=='input':
                assert f in (18432,18434) and s.reads<size
                i=ptr.index+c
                expected=s.reads
                # Prove address safety on the entire prefix *before* the
                # load, including every possible hidden prefix and tail.
                pre=[*domain,*s.path,*(() if honest else s.checks)]
                check_unsat([*pre,z.Or(i<0,i>=N,i!=expected)],(name,pc,'read'))
                fresh(ap+a,X[s.reads])
                s.reads+=1
            else:
                assert ptr.segment=='rc' and ptr.index+c==s.rc
                item=scalar(read(s.fp+a if f==16387 else ap+a))
                require(item%P<R)
                s.rc+=1
            next_pc(1,int(f>=18432))
        elif f==16423:
            assert a==b==-1 and c==1 and code[pc+1]==1
            assert read(s.fp+a)==Ptr('return',5 if s.fp else 0)
            if honest:
                check_unsat([*domain,*s.path],(name,honest,pc,'trap'))
            exits.append(pc)
        elif f==18438:
            assert b==-1 and c==1
            fresh(ap+a,z.IntVal(code[pc+1]))
            next_pc(2,1)
        elif f in (18442,18450):
            assert b==-1
            fresh(ap+a,read(s.fp+c if f==18442 else ap+c))
            next_pc(1,1)
        elif f in (16420,18468,18469,18470,18500):
            assert c==1
            value=code[pc+1]
            dst=s.fp+a if f==18469 else ap+a
            left=s.fp+b if f==18470 else ap+b
            if left in s.stack:
                src=read(left)
                fresh(dst,scalar(src)*value if f==18500 else offset(src,value))
            else:
                assert f!=18500
                fresh(left,offset(read(dst),-value))
            next_pc(2,int(f!=16420))
        elif f in (18473,18480,18481):
            dst=s.fp+a if f in (18473,18481) else ap+a
            l,r=ap+b,s.fp+c if f==18473 else ap+c
            if dst not in s.stack:
                fresh(dst,scalar(read(l))+scalar(read(r)))
            elif l not in s.stack:
                fresh(l,difference(read(dst),read(r)))
            elif r not in s.stack:
                fresh(r,difference(read(dst),read(l)))
            else:
                require((scalar(read(dst))-scalar(read(l))-scalar(read(r)))%P==0)
            next_pc(1,1)
        else:
            raise AssertionError((pc,f))
    assert seen=={pc for pc in boundaries if begin<=pc<end}
    return len(exits)


def prove(rows):
    counts={}
    for arm,record in rows.items():
        for module,row in record['artifacts'].items():
            name=METHODS[module]
            for honest in (True,False):
                n=evaluate(row,name,honest)
                counts[f'{arm}_{module}_{name}_{honest}']=n
                print(arm,module,name,honest,n,flush=True)
        row=record['artifacts']['frames']
        for honest,fault in ((True,1),(False,-1)):
            try:
                evaluate(row,'invoice',honest,fault)
            except AssertionError as error:
                context,status,model=error.args[0]
                assert status==z.sat and model[X[0]].as_long()==(255 if honest else 256)
                print('mutation',arm,honest,model[X[0]],flush=True)
            else:
                raise AssertionError('mutant accepted')
    return counts


if __name__=='__main__':
    assert __debug__
    print(prove({k:json.loads((HERE/f'emitted-{k}.json').read_text()) for k in sys.argv[1:] or 'AB'}))
