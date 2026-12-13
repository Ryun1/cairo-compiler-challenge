"""All byte inputs on both branches, including nested ranges and observable failures."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench as previous
from measure import ENV, WORK, digest, revision, verify

PROGRAMS = ("shift","mirror","nested","merged","ceiling","guarded","live","unused","digit")


def fixture(name):
    return (HERE if name!="digit" else HERE.parent/"induction")/(name+".cairo")


def source():
    parts = ["#[inline(never)]\n"+fixture(name).read_text() for name in PROGRAMS]
    parts.append("""
#[inline(never)]
fn record(x: u8, ref log: Array<u8>) {
    if x < 100 {
        log.append(0);
        log.append(x + 100);
    } else {
        log.append(1);
        log.append(x - 100);
    };
    log.append(x);
}

#[test]
fn effects() {
    let mut log = array![];
    record(99, ref log);
    record(100, ref log);
    assert!(log == array![0,199,99,1,0,100]);
}
#[test]
#[should_panic(expected: ('u8_add Overflow',))]
fn digit_overflows() {
    digit(169);
}
#[inline(never)]
fn after_join(x: u8) -> u8 {
    let y = if x < 100 { x + 100 } else { x - 100 };
    x + y
}
#[test]
#[should_panic(expected: ('u8_add Overflow',))]
fn join_overflows() {
    after_join(255);
}
""")
    for lo, hi in [(0,10),(10,36),(36,100),(100,169),(169,256)]:
        parts.append(f"#[test]\nfn batch_{lo}() {{")
        for x in range(lo,hi):
            shifted = x+100 if x<100 else x-100
            encoded = x+48 if x<10 else x+87
            parts.extend([
                f"    assert!(shift({x}) == {shifted});",
                f"    assert!(mirror({x}) == {shifted});",
                f"    assert!(nested({x}) == {0 if x<10 else x+230 if x<20 else 1});",
                f"    assert!(merged({x},false) == {x+48 if x<10 else x-10});",
                f"    assert!(guarded({x}) == {encoded if x<36 else 0});",
                f"    assert!(live({x}) == {(x-10)%256});",
                f"    assert!(unused({x}) == {x if x<128 else 0});",
            ])
            if encoded <= 255:
                parts.append(f"    assert!(digit({x}) == {encoded});")
        parts.append("}")
    parts.append("#[test]\nfn endpoints() {\n    assert!(merged(10,true) == 989);")
    maximum = 2**128 - 1
    for x in (0,1,2**127,maximum-2,maximum-1,maximum):
        parts.append(f"    assert!(ceiling({x}) == {x-123 if x==maximum else x+1});")
    parts.append("}")
    for fn,inputs in (("digit",range(36)), ("shift",range(0,256,4)),
                      ("nested",range(8,23)), ("guarded",range(0,64))):
        parts.append(f"#[test]\nfn {fn}_batch() {{")
        for x in inputs:
            result = {"digit":x+48 if x<10 else x+87, "shift":x+100 if x<100 else x-100,
                      "nested":0 if x<10 else x+230 if x<20 else 1,
                      "guarded":x+48 if x<10 else x+87 if x<36 else 0}[fn]
            parts.append(f"    assert!({fn}({x}) == {result});")
        parts.append("}")
    return "\n".join(parts)+"\n"


previous.source = source
review = previous.review

if __name__=="__main__":
    previous.main()
