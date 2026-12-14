"""Sentinels immediately outside the usable span expose off-by-one errors."""
from matrix import ty, value

CASES=[(side,w) for side in ('front','back') for w in (1,2,3,4)]
LENGTHS=(0,1,2,5,12)
FRAMES=[('front',1),('back',1),('front',2),('back',2)]


def method(side,width):
    t=ty(width)
    return f'''#[inline(never)]
pub fn {side}_{width}(mut s: Span<{t}>) -> Option<({t}, Span<{t}>)> {{
    if s.is_empty() {{ return None; }}
    Some((*s.pop_{side}().unwrap(), s))
}}
'''


def case(side,w,length):
    values=', '.join(value(i,w) for i in range(length+4))
    expected=', '.join(value(i+2+int(side=='front'),w) for i in range(length-1))
    if length:
        x=value(2 if side=='front' else length+1,w)
        check=f'''let (x, rest) = result.unwrap();
    assert!(x == {x});
    assert!(rest == array![{expected}].span());'''
    else:
        check='assert!(result.is_none());'
    return f'''#[test]
fn {side}_{w}_len_{length}() {{
    let data: Array<{ty(w)}> = array![{values}];
    let result = {side}_{w}(data.span().slice(2, {length}));
    {check}
}}
'''


def source():
    return '\n'.join([method(*key) for key in CASES]
                      +[case(*key,n) for key in CASES for n in LENGTHS])


def frames():
    return '\n'.join(method(*key) for key in FRAMES)
