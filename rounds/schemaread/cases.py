"""Derived record conversions and independent typed boundary samples."""
P=2**251+17*2**192+1
CASES={
    'tiny':('64','64'),
    'invoice':('64','64','64'),
    'epoch':('64','64','64','64'),
    'mixed':('64','64','64','128'),
    'batch':('64','64','64','64','64'),
    'record':('64','64','64','64','64','64'),
    'oversize':('64','64','64','64','64','64','64'),
    'allwide':('128','128','128','128'),
    'onefield':('64','128','128','128'),
}
WIDTHS=(8,16,32,8,16,32,8)


def method(name):
    schema=CASES[name]
    wire=name.capitalize()
    fields='\n'.join(f'    a{i}: u{t},' for i,t in enumerate(schema))
    targets=WIDTHS[:len(schema)]
    outputs=', '.join(f'u{t}' for t in targets)
    steps='\n'.join(f'    let v{i}: u{t} = row.a{i}.try_into()?;' for i,t in enumerate(targets))
    values=', '.join(f'v{i}' for i in range(len(schema)))
    return f'''#[derive(Copy, Drop, Serde)]
struct {wire} {{
{fields}
}}

#[inline(never)]
pub fn {name}(mut raw: Span<felt252>) -> Option<(({outputs}), Span<felt252>)> {{
    let row: {wire} = Serde::deserialize(ref raw)?;
{steps}
    Some((({values}), raw))
}}
'''


def values(name):
    n=len(CASES[name])
    widths=WIDTHS[:n]
    sample=list(range(1,n+1))
    cases=[sample[:i] for i in range(n+1)]
    cases.extend([sample+[57,89],[2**w-1 for w in widths]])
    for i,(w,t) in enumerate(zip(widths,CASES[name],strict=True)):
        for bad in (2**w,2**int(t),P-1):
            row=sample.copy()
            row[i]=bad
            cases.append(row)
    return cases


def test(name,i,xs):
    n=len(CASES[name])
    valid=len(xs)>=n and all(x<2**w for x,w in zip(xs[:n],WIDTHS))
    tail=', '.join(map(str,xs[n:]))
    result=', '.join(map(str,xs[:n]))
    body='    assert!(out.is_none());'
    if valid:
        body=f'''    let (fields, tail) = out.unwrap();
    assert!(fields == ({result}));
    assert!(tail == array![{tail}].span());'''
    words=', '.join(map(str,[17,31,*xs,77,91]))
    return f'''#[test]
fn {name}_{i}() {{
    let words = array![{words}];
    let out = {name}(words.span().slice(2, {len(xs)}));
{body}
}}
'''


def source():
    return '\n'.join([method(name) for name in CASES]+[
        test(name,i,xs) for name in CASES for i,xs in enumerate(values(name))])


def frames():
    return method('invoice')
