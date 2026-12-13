"""Checked constant projections, display routines and runtime controls."""
from pathlib import Path
import sys
import random

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench

P = 2**251 + 17*2**192 + 1
W = 2**128
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"


def digits(x,base):
    data = ""
    while x:
        x, digit = divmod(x,base)
        data = DIGITS[digit] + data
    return data or "0"


def source():
    chunks = ["""#[feature("byte-span")]
use core::byte_array::ToByteSpanTrait;
use core::to_byte_array::FormatAsByteArray;
#[inline(never)]
fn normalize(x: felt252) -> u256 { x.into() }
#[inline(never)]
fn dynamic(n:u32, d: NonZero<u32>) -> ByteArray {
    n.format_as_byte_array(d)
}
#[test]
fn variable_base() {
    assert!(dynamic(5,2) == "101");
    assert!(dynamic(18,10) == "18");
    assert!(dynamic(35,36) == "z");
}
#[test]
#[should_panic(expected: ('base must be > 1',))]
fn too_small() {
    let _ = 1_u32.format_as_byte_array(1);
}
#[test]
#[should_panic(expected: ('base must be <= 36',))]
fn too_large() {
    let _ = 1_u32.format_as_byte_array(37);
}
#[test]
fn check_values() {
"""]
    rng=random.Random(0x4104)
    inputs=[0,1,255,256,W-1,W,W+1,W*5+17,P-1,-1,-W,-(W+1)]
    for _ in range(12):
        value=rng.randrange(P)
        inputs.extend((value,-value))
    for value in inputs:
        x=value%P
        chunks.append(f"""    {{
        let v:felt252 = {value};
        let w:u256 = v.into();
        assert!(w == u256 {{ low: {x%W}, high: {x//W} }});
        assert!(w == normalize(v));
    }}""")
    chunks.append("}")
    chunks.append("#[test]\nfn fail_narrowing() {")
    for x in (W,W+1,P-1,-1,-2):
        chunks.append(f"    assert!(TryInto::<felt252,u128>::try_into({x}) == None);")
    chunks.append("}")
    for length in (0,5,31,32,60,61,62,63,64,90,127):
        letters="".join(chr(rng.randrange(97,122)) for _ in range(length))
        lo,hi=length//3,length*2//3
        quote=chr(92)+chr(34)
        chunks.append(f"""#[test]
fn span_{length}() {{
    let text: ByteArray = "{letters}";
    let span = text.span();
    assert!(format!("{{span:?}}") == "{quote}{letters}{quote}");
    assert!(format!("{{:?}}", span[{lo}..{hi}]) == "{quote}{letters[lo:hi]}{quote}");
}}""")
    for bits in (8,16,32,64,128,256):
        maximum=2**bits-1
        for spec,base in (("dec",10),("hex",16)):
            fmt="{}" if base==10 else "{:x}"
            name=f"{spec}_{bits}"
            chunks.append(f"""#[inline(never)]
fn {name}(x:u{bits}) -> ByteArray {{ format!("{fmt}",x) }}
#[test]
fn {name}_values() {{""")
            for x in (0,1,base-1,base,base+1,rng.randrange(maximum),maximum):
                chunks.append(f'    assert!({name}({x}) == "{digits(x,base)}");')
            chunks.append("}")
    for base in range(2,37):
        x=rng.randrange(2**32)
        chunks.append(f"""#[test]
fn base_{base}() {{
    assert!({x}_u32.format_as_byte_array({base}) == "{digits(x,base)}");
}}""")
    return "\n".join(chunks)+"\n"


if __name__ == "__main__":
    bench.source = source
    bench.main()
