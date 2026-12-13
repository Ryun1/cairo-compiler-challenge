"""Width and span boundary tests for scalar-only recursive forwarding."""
from cases import bench

P=2**251+17*2**192+1


def source():
    tests=[]
    for name,ty,legal,bad in (
        ("unsigned","u128",[0,1,2**64,2**128-1],[2**128,2**129,P-1]),
        ("signed","i32",[0,2**31-1,P-1,P-2**31],[2**31,P-2**31-1,2**128]),
        ("nested","Span<felt252>",[[0],[1,3],[2,8,9],[1,P-1]],[]),
    ):
        tests.append(f"""
#[derive(Copy, Drop, Serde)]
struct Record_{name} {{ tag: u16, amount: {ty}, enabled: bool }}
#[inline(never)]
fn decode_{name}(ref raw: Span<felt252>) -> Option<Array<Record_{name}>> {{
    Serde::deserialize(ref raw)
}}""")
        rows=[]
        for i in range(96):
            amount=legal[i%len(legal)]
            data=amount if isinstance(amount,list) else [amount]
            rows.append([i,*data,i%2])
        for n in (0,1,4,32,96):
            raw=[n]+sum(rows[:n],[])
            tests.append(f"""
#[test]
fn roundtrip_{name}_{n}() {{
    let expected=array!{raw};
    let mut raw=array!{raw+[73,89]}.span();
    let parsed=decode_{name}(ref raw).unwrap();
    assert!(raw==array![73,89].span());
    assert!(parsed.len()=={n});
    let mut encoded=array![];
    Serde::serialize(@parsed, ref encoded);
    assert!(encoded==expected);
}}""")
        for i,value in enumerate(bad):
            tests.append(f"""
#[test]
fn malformed_{name}_{i}() {{
    let mut raw=array!{[2]+rows[1]+[2,value,1,13]}.span();
    assert!(decode_{name}(ref raw).is_none());
    assert!(raw==array![1,13].span());
}}""")
    return "\n".join(tests)


if __name__=="__main__":
    bench.source=source
    bench.main()
