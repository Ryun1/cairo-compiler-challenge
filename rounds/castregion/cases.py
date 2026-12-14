"""Generate interleaved checked conversions with independent reference evaluation."""
from itertools import chain

P=2**251+17*2**192+1
CASES={
    'labels':['felt252','u64','u8'],
    'amounts':['felt252','u128','u64'],
    'wire':['felt252','u128','u32','u8'],
    'units':['u128','u64','u32'],
    'epochs':['u32','u16','u8'],
    'sides':['i64','i32','i8'],
    'delta':['i128','i64','i16'],
    'adjust':['i64','u16','u8'],
    'cross':['u64','u16','i8'],
    'signed':['felt252','i32','i8'],
    'turn':['i64','u16','i8'],
}
FRAMES=('labels','units','sides','wire')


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
    numbers=sorted(x for x in v if a<=x<=b)
    return sorted(set((x,1) for x in numbers)|set((0,y) for y in numbers)|
                  {(numbers[-1],numbers[0]),(numbers[-1],numbers[-1]),(0,0)})


def outcome(name,pair):
    prev,*types=CASES[name]
    result=[]
    for x in pair:
        if prev=='felt252' and types[0].startswith('i') and x>P//2:
            x-=P
        for t in types:
            lo,hi=bounds(t)
            if not lo<=x<=hi:
                return 'None'
        result.append(x)
    return f'Some(({result[0]}, {result[1]}))'


def method(name):
    src,*types=CASES[name]
    steps='\n'.join(f'    let {var}: {t} = {var}.try_into()?;' for t in types for var in 'xy')
    return f'''#[inline(never)]
pub fn {name}(x: {src}, y: {src}) -> Option<({types[-1]}, {types[-1]})> {{
{steps}
    Some((x, y))
}}
'''


def trial(name,i,xy):
    return f'''#[test]
fn {name}_{i}() {{
    assert!({name}({xy[0]}, {xy[1]}) == {outcome(name,xy)});
}}
'''


def source():
    return '\n'.join(chain(
        (method(name) for name in CASES),
        (trial(name,i,x) for name in CASES for i,x in enumerate(values(name)))))


def frames():
    return '\n'.join(method(name) for name in FRAMES)
