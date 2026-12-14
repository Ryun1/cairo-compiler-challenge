"""Generate typed projections and controls with sentinel values outside each span."""
from matrix import ty, value, tuple_of

CASES={
    'single':([6],1),'double':([4,7],1),
    'contiguous':([0,1,2,3],1),'offset':([2,3,4],1),
    'scatter':([3,7,1,5],1),'zero':([0,6,1,7],1), 'middle':([3,0,2],1),
    'reverse':([3,2,1,0],1),'pair':([7,2,4],2),
    'triples':([1,3,7,9],3),'large':([15,2,5],4),'wide':([15,4,3],5),
    'last':([12,1,15],1),'beyond':([16,2,3],1),'repeat':([7,3,7],1),
}
FRAMES=['double','zero','pair','large']


def method(name):
    positions,width=CASES[name]
    item=ty(width)
    output=tuple_of([item]*len(positions)+[f"Span<{item}>"])
    n=max(positions)+1
    values=tuple_of([f'*data.get({i})?.unbox()' for i in positions]+[f'data.slice({n}, data.len()-{n})'])
    return f'''#[inline(never)]
pub fn read_{name}(data: Span<{item}>) -> Option<{output}> {{
    Some({values})
}}
'''


def case(name,length):
    positions,width=CASES[name]
    n=max(positions)+1
    values=', '.join(value(i,width) for i in range(n+4))
    if length<n:
        verify='if let Some('+tuple_of(['_']*(len(positions)+1))+') = result { panic!("unexpected"); }'
    else:
        names=[f'v{i}' for i in range(len(positions))]
        checks=[f'assert!({name} == {value(i+2,width)});' for name,i in zip(names,positions,strict=True)]
        checks.append(f'assert!(rest.len() == {length-n});')
        checks.extend(f'assert!(*rest.at({i}) == {value(i+n+2,width)});' for i in range(length-n))
        names.append('rest')
        verify=f'let {tuple_of(names)} = result.unwrap();\n    '+'\n    '.join(checks)
    return f'''#[test]
fn {name}_{length}() {{
    let data: Array<{ty(width)}> = array![{values}];
    let result = read_{name}(data.span().slice(2, {length}));
    {verify}
}}
'''


def lengths(name):
    p,_=CASES[name]
    return sorted({0,*p,*(i+1 for i in p),max(p)+2})


def source():
    return '\n'.join([method(name) for name in CASES]
                      +[case(name,n) for name in CASES for n in lengths(name)])


def frames():
    return '\n'.join(method(name) for name in FRAMES)
