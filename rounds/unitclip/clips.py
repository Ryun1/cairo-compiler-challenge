"""Exercise genuine typed span views, including hidden prefix/suffix values."""
from matrix import ty, value

CASES=[(side,w) for side in ('front','back') for w in (1,2,3,4)]
LENGTHS=(0,1,2,5,12)


def method(side,width):
    t=ty(width)
    start=int(side=='front')
    return f'''#[inline(never)]
pub fn {side}_{width}(s: Span<{t}>) -> Option<Span<{t}>> {{
    Some(s.slice({start}, s.len().checked_sub(1)?))
}}
'''


def case(side,w,length):
    values=', '.join(value(i,w) for i in range(length+4))
    expected=', '.join(value(i+2+int(side=='front'),w) for i in range(length-1))
    if length:
        check=f'assert!(result.unwrap() == array![{expected}].span());'
    else:
        check='assert!(result.is_none());'
    return f'''#[test]
fn {side}_{w}_len_{length}() {{
    let input: Array<{ty(w)}> = array![{values}];
    let result = {side}_{w}(input.span().slice(2, {length}));
    {check}
}}
'''


def module(spec):
    return 'use core::num::traits::CheckedSub;\n\n'+'\n'.join(method(*key) for key in spec)


def source():
    return module(CASES)+'\n'+'\n'.join(case(*key,k) for key in CASES for k in LENGTHS)


def frames():
    return module([('front',1),('back',1),('front',2),('back',2)])
