"""Independent buffers, boundaries, ordered scalar comparisons, and application wrappers."""
from pathlib import Path

HERE = Path(__file__).resolve().parent


def source():
    code = [(HERE/f"{f}.cairo").read_text() for f in ("equal","custom")]
    def test(name,body,panic=False):
        attr="#[should_panic(expected: ('reached seven',))]\n" if panic else ""
        code.append(f"#[test]\n{attr}fn {name}() {{ {body}; }}")
    for n in [*range(19),31,32,33,63,64,65,95,96,97,257]:
        a=[(i*211+5)%8191 for i in range(n)]
        def check(name,b):
            test(name+f"_{n}",f"assert!(same(array!{a}.span(), array!{b}.span()) == {str(a==b).lower()})")
        check("equal",a)
        check("longer",a+[51])
        if n:
            check("head",[1]+a[1:])
            check("tail",a[:-1]+[0])
    for pos in range(26):
        a=list(range(26))
        b=a[:]
        b[pos]^=1
        test(f"position_{pos}",f"assert!(!same(array!{a}.span(), array!{b}.span()))")
    # Independent allocations with different offsets. Primitive boundaries
    # include zero, extrema, and signed i128 minimum.
    for w in (8,16,32,64,128):
        for signed in (True,False):
            t=("i" if signed else "u")+str(w)
            low=-2**(w-1) if signed else 0
            high=2**(w-int(signed))-1
            seq=[high,low,0,1,low,high]*3
            for pos in (-1,1,8,9,16,17):
                b=seq[:]
                if pos!=-1:
                    b[pos]=1 if b[pos]!=1 else 0
                name="same" if pos==-1 else str(pos)
                test(f"offset_{t}_{name}",
                    f"let lhs:Array<{t}>=array!{[0]+seq}; let rhs:Array<{t}>=array!{[1,2]+b}; "
                    f"assert!((lhs.span().slice(1,18)==rhs.span().slice(2,18))=={str(seq==b).lower()})")
    for name,values in (
        ("felt",[(2**251+17*2**192-i) for i in range(42)]),
        ("bytes",[0,255,1,0,1,254]*7),
        ("words",[f"{i}_u8.into()" for i in range(42)]),
    ):
        seq=", ".join(map(str,values))
        test(f"valid_{name}",f"assert!({name}(array![{seq}].span(),array![{seq}].span()))")
    def wrap(a):
        return "array!["+",".join(f"V{{tag:{v}}}" for v in a)+"].span()"
    for idx in range(18):
        a=[1]*19
        a[idx+1]=7
        b=[2]*19
        b[idx]=1
        test(f"custom_stop_{idx}",f"assert!(!distinct({wrap(a)},{wrap(b)}))")
        test(f"custom_panic_{idx}",f"distinct({wrap(a)},{wrap([2]*19)})",True)
    test("custom_length",f"assert!(!distinct({wrap([7])},{wrap([])}))")
    test("custom_equal",f"assert!(distinct({wrap([1]*21)},{wrap([2]*21)}))")
    def packets(a):
        return "array!["+",".join(f"Packet{{data:{v}}}" for v in a)+"]"
    test("custom_masked",f"assert!(masked(@{packets(range(21))},@{packets(range(255,234,-1))}))")
    code.append("""
#[derive(Drop)]
struct Meter { token: u128 }
impl MeterEq of PartialEq<Meter> {
    fn eq(lhs:@Meter,rhs:@Meter) -> bool {
        let gas=core::testing::get_available_gas();
        gas>*lhs.token && gas>*rhs.token
    }
}
#[test]
#[available_gas(4000000)]
fn custom_metered() {
    let mut a=array![];
    let mut b=array![];
    let mut n=0_u32;
    while n<17 {
        a.append(Meter {token:0});
        b.append(Meter {token:1});
        n+=1;
    };
    assert!(a==b);
}
""")
    return "\n".join(code).replace(">=array!","> = array!")+"\n"


def contract():
    code=[(HERE/"contract.cairo").read_text()]
    for n in (0,1,7,8,9,16,17,32,96,257,1024):
        before=[(i*7+11)%4093 for i in range(n)]
        def test(name,payload):
            both=[n,*before,len(payload),*payload]
            answer=int(before==payload)
            entries=["same","records"] if n<=257 else ["same"]
            for entry in entries:
                code.append(f"""
#[test]
fn {entry}_{name}_{n}() {{
    let frame=array!{both};
    let answer=Directory::__external::{entry}(frame.span());
    assert!(answer.len()==1);
    assert!(*answer.at(0)=={answer});
}}""")
        test("equal",before)
        test("longer",before+[0])
        if n:
            for label,i in (("head",0),("middle",n//2),("tail",n-1)):
                data=before[:]
                data[i]^=1
                test(label,data)
    return "\n".join(code)+"\n"
