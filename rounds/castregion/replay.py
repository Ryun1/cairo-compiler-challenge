"""Symbolic execution of actual two-input and snapshot region wrappers."""
from dataclasses import dataclass,replace
import json
import re
import sys
from unittest.mock import patch
import z3 as z

from benchmark import HERE,cases
sys.path.append(str(HERE.parent/'castchain'))
import image
from image import P,R,K

X,Y,N=z.Ints('first second length')
TRIAL=('pair','last','live','classify')
DIV='(memory[ap + 3], memory[ap + 4]) = divmod(memory[fp + '
hint=image.hint


def arguments(src):
    for r in (-4,-3):
        if src==f'{DIV}{r}], {R})':
            _,record=hint(f'{DIV}-3], {R})')
            return ('div',r),record.replace('FP, offset: -3',f'FP, offset: {r}')
    return hint(src)


def verify(row):
    with patch.object(image,'hint',arguments):
        return image.verify(row)


@dataclass(frozen=True)
class Ptr:
    segment:str
    index:object


@dataclass
class State:
    pc:int
    ap:int
    stack:dict
    checks:tuple=()
    path:tuple=()
    rc:int=0
    reads:int=0


def check_unsat(claim,context):
    s=z.SolverFor('QF_LIA')
    s.set(timeout=8000)
    s.add(*claim)
    status=s.check()
    assert status==z.unsat,(context,status,s.model() if status==z.sat else s.reason_unknown())


def scalar(x):
    assert isinstance(x,z.ArithRef),x
    return x


def offset(value,n):
    if isinstance(value,Ptr):
        return Ptr(value.segment,value.index+n)
    return value+n


def difference(a,b):
    if isinstance(a,Ptr):
        assert isinstance(b,Ptr) and a.segment==b.segment=='input'
        return a.index-b.index
    return scalar(a)-scalar(b)


def match(value,expected):
    if isinstance(value,Ptr) or isinstance(expected,Ptr):
        return (value.index==expected.index if isinstance(value,Ptr) and isinstance(expected,Ptr)
                and value.segment==expected.segment else z.BoolVal(False))
    return scalar(value)%P==expected%P


def spec(name):
    span=name in ('pair','last')
    if name in TRIAL:
        source='felt252' if span else 'u128'
        i,j='u8','u32' if name!='classify' else 'u64'
    else:
        source,*dest=cases.CASES[name]
        i=j=dest[-1]
    lo,hi=cases.bounds(source)
    pre=[X>=lo,X<=hi,Y>=lo,Y<=hi]
    xl,xh=cases.bounds(i)
    yl,yh=cases.bounds(j)
    eligible=z.And(X>=xl,X<=xh,Y>=yl,Y<=yh)
    stack={-5:Ptr('rc',0),-4:X,-3:Y,-2:Ptr('frame',0),-1:Ptr('return',0)}
    good=[X,Y]
    if span:
        pre.extend([N>=0,N<P])
        eligible=z.And(eligible,N>=2)
        stack[-4]=Ptr('input',z.IntVal(0))
        stack[-3]=Ptr('input',N)
        start,end=(2,N) if name=='pair' else (0,N-2)
        good.extend([Ptr('input',start),Ptr('input',end)])
    if name=='live':
        good.append(X)
    if name=='classify':
        good=[X]
        first,second=[int.from_bytes(v,'big') for v in (b'first',b'second')]
        bad=[z.If(z.And(X<2**64,Y>=2**64),second,first)]
    else:
        bad=[0]*len(good)
    return stack,pre,eligible,[0,*good],[1,*bad]


def evaluate(row,name,index,honest,fault=None):
    code=row['words'].copy()
    if fault is not None:
        code[code.index(R-256)]+=fault
    starts=row['entries']
    begin=starts[index]
    end=(starts+[len(code)])[index+1]
    stack,domain,eligible,good,bad=spec(name)
    if fault is not None:
        domain.append(Y==1)
    with patch.object(image,'hint',arguments):
        boundaries,hints=image.parse(row)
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
            base=0 if reg=='fp' else ap
            return (scalar(read(base+i))+k)%P
        def witness(i,w):
            x=w if honest else z.Int(f'h_{pc}_{i}')
            if not honest:
                require(z.And(x>=0,x<P))
            fresh(ap+i,x)
        if pc in hints:
            kind,*args=hints[pc]
            if kind=='div':
                assert f==18434
                v=scalar(read(args[0]))%P
                witness(3,v/R)
                witness(4,v%R)
            elif kind=='split':
                assert f==18500
                v=scalar(read(ap-1))%P
                q=z.If(v/K>R-2,R-2,v/K)
                witness(0,q)
                witness(1,v-q*K)
            else:
                assert f==2566
                l,r=map(hint_value,args)
                witness(0,z.If(l<r if kind=='<' else l<=r,1,0))
        if f==8331:
            assert (a,b,c)==(-2,-1,-1)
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
        elif f in (16386,16387,18432,18434):
            ptr=read(ap+b if f==18432 else b)
            assert isinstance(ptr,Ptr)
            if ptr.segment=='input':
                assert f in (18432,18434) and name in ('pair','last') and s.reads<2
                i=ptr.index+c
                expected=s.reads if name=='pair' else N-1-s.reads
                # Prove address safety on the entire prefix *before* the
                # load, including every possible hidden prefix and tail.
                pre=[*domain,*s.path,*(() if honest else s.checks)]
                check_unsat([*pre,z.Or(i<0,i>=N,i!=expected)],(name,pc,'read'))
                fresh(ap+a,(X,Y)[s.reads])
                s.reads+=1
            else:
                assert ptr==Ptr('rc',0) and c==s.rc
                item=scalar(read(a if f==16387 else ap+a))
                require(item%P<R)
                s.rc+=1
            next_pc(1,int(f>=18432))
        elif f==16423:
            assert a==b==-1 and c==1 and code[pc+1]==1
            assert read(a)==Ptr('return',0)
            if honest:
                check_unsat([*domain,*s.path],(name,honest,pc,'trap'))
            exits.append(pc)
        elif f==18438:
            assert b==-1 and c==1
            fresh(ap+a,z.IntVal(code[pc+1]))
            next_pc(2,1)
        elif f in (18442,18450):
            assert b==-1
            fresh(ap+a,read(c if f==18442 else ap+c))
            next_pc(1,1)
        elif f in (16420,18468,18469,18470,18500):
            assert c==1
            value=code[pc+1]
            dst=a if f==18469 else ap+a
            left=b if f==18470 else ap+b
            if left in s.stack:
                src=read(left)
                fresh(dst,scalar(src)*value if f==18500 else offset(src,value))
            else:
                assert f!=18500
                fresh(left,offset(read(dst),-value))
            next_pc(2,int(f!=16420))
        elif f in (18473,18480,18481):
            dst=a if f in (18473,18481) else ap+a
            l,r=ap+b,c if f==18473 else ap+c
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
            names=TRIAL if module=='trial' else cases.FRAMES
            assert len(names)==len(row['entries'])
            for i,name in enumerate(names):
                for honest in (True,False):
                    n=evaluate(row,name,i,honest)
                    counts[f'{arm}_{module}_{name}_{honest}']=n
                    print(arm,module,name,honest,n,flush=True)
        row=record['artifacts']['frames']
        for honest,fault in ((True,1),(False,-1)):
            try:
                evaluate(row,'labels',0,honest,fault)
            except AssertionError as error:
                context,status,model=error.args[0]
                assert status==z.sat and model[X].as_long()==(255 if honest else 256)
                print('mutation',arm,honest,model[X],flush=True)
            else:
                raise AssertionError('mutant accepted')
    return counts


if __name__=='__main__':
    assert __debug__
    print(prove({k:json.loads((HERE/f'emitted-{k}.json').read_text()) for k in sys.argv[1:] or 'AB'}))
