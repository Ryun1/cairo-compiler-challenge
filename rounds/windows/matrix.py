"""Generate user-shaped fixed reads, with hidden backing words on both sides."""

CASES=[(n,1) for n in (1,2,3,4,5,8,12,16,17)] + [(4,2),(3,3),(16,4),(16,5)]


def ty(width):
    return {1:'felt252', 2:'u256'}.get(width,'('+', '.join(['felt252']*width)+')')


def value(i,width):
    k=10*i
    if width==1:
        return str(k+1)
    if width==2:
        return f'u256 {{ low: {k+1}, high: {k+2} }}'
    return '('+', '.join(str(k+j+1) for j in range(width))+')'


def tuple_of(items):
    return '('+', '.join(items)+',)'


def method(n,w):
    item=ty(w)
    output=tuple_of([item]*n)
    values=tuple_of([f'*data.get({i})?.unbox()' for i in range(n)])
    return f'''#[inline(never)]
pub fn read_{n}_{w}(data: Span<{item}>) -> Option<{output}> {{
    Some({values})
}}
'''


def case(n,w,label,k):
    # Generate independent checks because core tuple equality need not
    # cover every tuple arity. Use named members instead of another get.
    values=', '.join(value(i,w) for i in range(n+4))
    if k<n:
        verify='if let Some('+tuple_of(['_']*n)+') = result { panic!("long result"); }'
    else:
        names=[f'v{i}' for i in range(n)]
        checks=[f'assert!({name} == {value(i+2,w)});' for i,name in enumerate(names)]
        verify=f'let {tuple_of(names)} = result.unwrap();\n    '+'\n    '.join(checks)
    return f'''#[test]
fn {label}_{n}_{w}() {{
    let data: Array<{ty(w)}> = array![{values}];
    let result = read_{n}_{w}(data.span().slice(2, {k}));
    {verify}
}}
'''


def checks(n):
    return [('empty',0),('short',n-1),('exact',n),('long',n+1)]


def source():
    methods=[method(n,w) for n,w in CASES]
    tests=[case(n,w,name,k) for n,w in CASES for name,k in checks(n)]
    return '\n'.join(methods+tests)


def frames():
    return '\n'.join(method(n,w) for n,w in [(3,1),(4,1),(8,1),(4,2)])
