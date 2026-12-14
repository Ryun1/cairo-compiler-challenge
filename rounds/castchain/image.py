"""Independent reassembly of signed immediates and complete hint records."""
import re
import benchmark
from views_check import wrapper

P=2**251+17*2**192+1
R=2**128
K=P//R
REF=r'memory\[([af]p) \+ (-?\d+)\]'


def cell(reg,off):
    return f'CellRef {{ register: {reg.upper()}, offset: {off} }}'


def imm(n):
    return f'Immediate(BigIntAsHex {{ value: {n} }})'


def value(s):
    if s.isdigit():
        return int(s),imm(s)
    m=re.fullmatch(REF,s)
    if m:
        return (m[1],int(m[2]),0),f'Deref({cell(*m.groups())})'
    m=re.fullmatch(rf'\({REF} \+ (-?\d+)\) % PRIME',s)
    assert m,s
    desc=f'BinOp(BinOpOperand {{ op: Add, a: {cell(m[1],m[2])}, b: {imm(m[3])} }})'
    return (m[1],int(m[2]),int(m[3])),desc


def hint(src):
    m=re.fullmatch(r'memory\[ap \+ 0\] = (.+) (<=?) (.+)',src)
    if m:
        tag='TestLessThanOrEqual' if m[2]=='<=' else 'TestLessThan'
        a,aa=value(m[1])
        b,bb=value(m[3])
        desc=f'{tag} {{ lhs: {aa}, rhs: {bb}, dst: {cell("ap",0)} }}'
        return (m[2],a,b),desc
    if src==f'(memory[ap + 3], memory[ap + 4]) = divmod(memory[fp + -3], {R})':
        desc=(f'DivMod {{ lhs: Deref({cell("fp",-3)}), rhs: {imm(R)}, '
              f'quotient: {cell("ap",3)}, remainder: {cell("ap",4)} }}')
        return ('div',),desc
    m=re.fullmatch(r'\(value, scalar\) = \(memory\[ap \+ -1\], (\d+)\)\n'
                   r'x = min\(value // scalar, (\d+)\)\n'
                   r'y = value - x \* scalar\n'
                   r'memory\[ap \+ 0\] = x\nmemory\[ap \+ 1\] = y',src)
    assert m and int(m[1])==K and int(m[2])==R-2,src
    desc=(f'LinearSplit {{ value: Deref({cell("ap",-1)}), scalar: {imm(K)}, '
          f'max_x: {imm(R-2)}, x: {cell("ap",0)}, y: {cell("ap",1)} }}')
    return ('split',),desc


def instruction(op):
    # The capture stores signed BigInts directly, before encoding as felts.
    neg=re.search(r'\] \+ (-(\d+))(?:, ap\+\+)?;$',op)
    if not neg:
        return wrapper.instruction(op)
    line=op[:neg.start(1)]+op[neg.start(2):]
    a,n=wrapper.instruction(line)
    assert n==int(neg[2])
    return [a,-n]


def parse(row):
    starts=row['entries']
    assert starts[0]==0 and starts==sorted(set(starts))
    assert list(map(int,re.findall(r'^.*@F(\d+)\(',row['named'],re.M)))==list(range(len(starts)))
    words,records=[],[]
    hints={}
    boundaries=set()
    lines=iter(row['casm'].splitlines())
    for line in lines:
        pc=len(words)
        if line.startswith('%{'):
            if line=='%{':
                body=[]
                while (line:=next(lines))!='%}':
                    body.append(line)
                src='\n'.join(body)
            else:
                assert line.endswith(' %}')
                src=line[3:-3]
            hints[pc],rec=hint(src)
            records.append(f'({pc}, [Core(Core({rec}))])')
            line=next(lines)
        op,sep,n=line.partition(' // ')
        assert sep and int(n)==pc
        boundaries.add(pc)
        words.extend(instruction(op))
    assert set(starts)<=boundaries
    assert words==row['words']
    assert '['+', '.join(records)+']'==row['hints']
    return boundaries,hints


def verify(row):
    parse(row)
    starts=row['entries']
    return [row['words'][a:b] for a,b in zip(starts,starts[1:]+[len(row['words'])],strict=True)]
