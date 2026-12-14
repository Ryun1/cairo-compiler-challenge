"""Generate typed chains and hostile values, with independent Python oracles."""
from itertools import chain

P=2**251+17*2**192+1
CASES={
    'wire':['felt252','u64','u8'],
    'word':['felt252','u128','u64'],
    'split':['felt252','u128','u16'],
    'long':['felt252','u128','u64','u32','u16','u8'],
    'quantity':['u128','u64','u32'],
    'units':['u32','u16','u8'],
    'signed':['i64','i32','i8'],
    'adjust':['i128','i64','i16'],
    'narrow':['i64','u16','u8'],
    'widen':['u64','u16','i8'],
    'negative':['felt252','i32','i8'],
    'turn':['i64','u16','i8'],
}
FRAMES=('wire','word','quantity','signed','long')


def bounds(t):
    if t=='felt252':
        return 0,P-1
    k=2**int(t[1:])
    return (0,k-1) if t[0]=='u' else (-k//2,k//2-1)


def values(name):
    types=CASES[name]
    a,b=bounds(types[0])
    v={a,b,-1,0,1}
    for t in types[1:]:
        for edge in bounds(t):
            v.update((edge-1,edge,edge+1))
            if types[0]=='felt252' and edge<0:
                v.update((P+edge-1,P+edge,P+edge+1))
    return sorted(x for x in v if a<=x<=b)


def outcome(name,x):
    prev,*types=CASES[name]
    if prev=='felt252' and types[0].startswith('i') and x>P//2:
        x-=P
    for t in types:
        lo,hi=bounds(t)
        if not lo<=x<=hi:
            return 'None'
    return f'Some({x})'


def method(name):
    src,*types=CASES[name]
    steps='\n'.join(f'    let x: {t} = x.try_into()?;' for t in types)
    return f'''#[inline(never)]
pub fn {name}(x: {src}) -> Option<{types[-1]}> {{
{steps}
    Some(x)
}}
'''


def trial(name,i,x):
    return f'''#[test]
fn {name}_{i}() {{
    assert!({name}({x}) == {outcome(name,x)});
}}
'''


def source():
    return '\n'.join(chain(
        (method(name) for name in CASES),
        (trial(name,i,x) for name in CASES for i,x in enumerate(values(name)))))


def frames():
    return '\n'.join(method(name) for name in FRAMES)
