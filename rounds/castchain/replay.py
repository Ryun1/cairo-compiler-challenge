"""Check actual CASM arithmetic paths with honest and arbitrary field witnesses."""
from dataclasses import dataclass,replace
import json
import sys
import z3 as z

from benchmark import HERE,cases
from image import P,R,K,parse

X=z.Int('input')
TRIAL={
    'narrow':['felt252','u64','u8'],
    'split':['felt252','u128','u32'],
    'signed':['i128','i64','i8'],
    'expose':['felt252','u64','u32','u16','u8'],
    'field_signed':['felt252','i32','i8'],
    'different':['felt252','u64','u8'],
}


@dataclass(frozen=True)
class Ptr:
    segment:str
    index:int


@dataclass
class State:
    pc:int
    ap:int
    stack:dict
    checks:tuple=()
    path:tuple=()
    rc:int=0


def check_unsat(claim,context):
    s=z.SolverFor('QF_LIA')
    s.set(timeout=8000)
    s.add(*claim)
    status=s.check()
    assert status==z.unsat,(context,status,s.model() if status==z.sat else s.reason_unknown())


def scalar(x):
    assert isinstance(x,z.ArithRef),x
    return x


def evaluate(row,name,index,honest,types,fault=None):
    code=row['words'].copy()
    if fault is not None:
        # A stronger constraint can reject a valid honest witness.
        # A weaker one can admit a dishonest byte that should be rejected.
        code[code.index(R-256)]+=fault
    starts=row['entries']
    begin=starts[index]
    end=(starts+[len(code)])[index+1]
    source,*dest=types
    lo,hi=cases.bounds(source)
    first,last=cases.bounds(dest[-1])
    eligible=z.And(X>=first,X<=last)
    if name=='field_signed':
        eligible=z.Or(X<=last,X>=P+first)
    boundaries,hints=parse(row)
    stack={-4:Ptr('rc',0),-3:X,-2:Ptr('frame',0),-1:Ptr('return',0)}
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
            # The adversarial run quantifies arbitrary canonical felts for
            # every hint target. The fixed-width RC cells remain mandatory.
            x=w if honest else z.Int(f'h_{pc}_{i}')
            if not honest:
                require(z.And(x>=0,x<P))
            fresh(ap+i,x)
        if pc in hints:
            kind,*args=hints[pc]
            if kind=='div':
                assert f==18434
                v=X%P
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
            cells=4 if name=='expose' else 1
            assert read(ap-cells-2)==Ptr('rc',s.rc)
            tag=scalar(read(ap-cells-1))
            failure=0
            if name=='different':
                failure=z.If(X>=2**64,int.from_bytes(b'word','big'),int.from_bytes(b'byte','big'))
            expected=z.If(eligible,X%P,failure)
            correct=z.And(tag%P==z.If(eligible,0,1),*[scalar(read(ap-i))%P==expected
                                                      for i in range(1,cells+1)])
            pre=[X>=lo,X<=hi,*s.path]
            post=z.And(*s.checks,correct)
            # Honest inputs must satisfy *all* assertions on the chosen path.
            # Arbitrary hints must never admit a wrong result.
            bad=z.Not(post) if honest else z.And(*s.checks,z.Not(correct))
            check_unsat(pre+[bad],(name,honest,pc,len(exits)))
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
        elif f in (16386,16387,18434):
            assert read(b)==Ptr('rc',0) and c==s.rc,(pc,a,b,c,s.rc)
            item=scalar(read(a if f==16387 else ap+a))
            require(item%P<R)
            s.rc+=1
            next_pc(1,int(f==18434))
        elif f==16423:
            assert a==b==-1 and c==1 and code[pc+1]==1
            assert read(a)==Ptr('return',0)
            # This impossible constraint is a deliberate trap. It rejects
            # all attempted witnesses and must never fire on honest hints.
            if honest:
                check_unsat([X>=lo,X<=hi,*s.path],(name,honest,pc,'trap'))
            exits.append(pc)
        elif f==18438:
            assert b==-1 and c==1
            fresh(ap+a,z.IntVal(code[pc+1]))
            next_pc(2,1)
        elif f==18442:
            assert b==-1
            fresh(ap+a,read(c))
            next_pc(1,1)
        elif f in (16420,18468,18469,18470,18500):
            assert c==1
            value=code[pc+1]
            dst=a if f==18469 else ap+a
            left=b if f==18470 else ap+b
            if left in s.stack:
                src=read(left)
                if isinstance(src,Ptr):
                    assert f==18470 and src.segment=='rc'
                    fresh(dst,Ptr(src.segment,src.index+value))
                else:
                    fresh(dst,src*value if f==18500 else src+value)
            else:
                assert f!=18500
                fresh(left,scalar(read(dst))-value)
            next_pc(2,int(f!=16420))
        elif f in (18480,18481):
            dst=a if f==18481 else ap+a
            l,r=ap+b,ap+c
            if dst not in s.stack:
                fresh(dst,scalar(read(l))+scalar(read(r)))
            elif l not in s.stack:
                fresh(l,scalar(read(dst))-scalar(read(r)))
            elif r not in s.stack:
                fresh(r,scalar(read(dst))-scalar(read(l)))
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
            spec=TRIAL if module=='trial' else {k:cases.CASES[k] for k in cases.FRAMES}
            assert len(spec)==len(row['entries'])
            for i,(name,types) in enumerate(spec.items()):
                for honest in (True,False):
                    n=evaluate(row,name,i,honest,types)
                    counts[f'{arm}_{module}_{name}_{honest}']=n
                    print(arm,module,name,honest,n,flush=True)
        row=record['artifacts']['frames']
        for honest,fault in ((True,1),(False,-1)):
            try:
                evaluate(row,'wire',0,honest,cases.CASES['wire'],fault)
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
