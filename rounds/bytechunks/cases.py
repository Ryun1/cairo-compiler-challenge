"""Adversarial short, sliced, reversed, cloned and malformed byte arrays."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'induction'))
import bench


def wire(bs):
    n=len(bs)//31
    full=[int.from_bytes(bs[i:i+31],"big") for i in range(0,31*n,31)]
    tail=bs[31*n:]
    return [n,*full,int.from_bytes(tail,"big"),len(tail)]


def source():
    code=[(HERE/f'{file}.cairo').read_text() for file in ('stream','helpers')]
    def test(name,body):
        code.append(f'#[test]\nfn {name}() {{ {body}; }}')
    patterns=bytes([0,1,2,127,128,254,255,1,1,0,0,9,0,1,255,0,0,1,1,0,1,255])*8
    for n in [*range(33),46,47,48,61,62,63,65,92,94,96]:
        bs=patterns[:n]
        test(f"roundtrip_{n}",f"let t=decode(array!{wire(bs)}.span()); verify(@t,array!{list(bs)}.span())")
    for val in [0,1,255]:
        for n in [1,15,16,17,30,31,32,62,63]:
            bs=bytes([val])*n
            test(f"sentinel_{val}_{n}",
                 f"let t=decode(array!{wire(bs)}.span()); verify(@t,array!{list(bs)}.span())")
    for start in range(31):
        for end in [31,66,91]:
            bs=patterns[:95]
            test(f"part_{start}_{end}",
                 f"let t=decode(array!{wire(bs)}.span()); part(@t,{start},{end},array!{list(bs[start:end])}.span())")
    for lo,hi in [(0,0),(1,1),(33,33),(57,61),(61,72),(76,79),(91,95),(95,95)]:
        bs=patterns[:95]
        test(f"end_{lo}_{hi}",f"let t=decode(array!{wire(bs)}.span()); part(@t,{lo},{hi},array!{list(bs[lo:hi])}.span())")
    for n in [0,1,2,8,15,16,17,30,31,32,62,63,96,310]:
        txt=''.join(chr(65+i%26) for i in range(n))
        setup=f'let input: ByteArray = "{txt}"; '
        test(f"sum_{n}",setup+f"assert!(score(@input)=={sum(map(ord,txt))})")
        test(f"first_{n}",setup+f"assert!(fresh(@input)=={'Some(65)' if n else 'None'})")
        test(f"match_{n}",setup+"assert!(same(input.span(),input.span()))")
    for i,raw in enumerate([[],[0],[0,0],[0,0,31],[0,1,0],[0,256,1],[0,2**240,30],
                            [1,2**248,0,0],[1,0,0],[2,1],[2**250,2,1,0]]):
        test(f"reject_{i}",f"reject(array!{raw}.span())")
    code.append('''
#[test]
fn offsets() {
    let a: ByteArray = "xabcdefghijklmnopqrstuvwxyz12345";
    let b: ByteArray = "yabcdefghijklmnopqrstuvwxyz12345";
    let c: ByteArray = "abcdefghijklmnopqrstuvwxyz12345";
    let x = a.span();
    let y = b.span();
    assert!(!same(x, y));
    assert!(same(x[1..32],y[1..32]));
    assert!(same(x[1..32],c.span()));
    assert!(same(x[1..21],y[1..21]));
    assert!(!same(x[2..21],y[1..20]));
    assert!(!same(x[1..32],y[1..31]));
    assert!(x.get(2..1).is_none());
    assert!(x.get(0..33).is_none());
    assert!(same(x[1..31][3..18],y[4..19]));
}
#[test]
#[should_panic]
fn invalid_range() {
    let data: ByteArray = "abc";
    let _ = read_all(data.span()[2..4]);
}
''')
    return "\n".join(code)


if __name__=="__main__":
    bench.source=source
    bench.main()
