"""Independent endian vectors and negative controls for two-way lane packing."""
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"induction"))
import bench
from measure import ENV, WORK, digest, revision

R = 2**64


def source():
    code = [(HERE/"pair.cairo").read_text().replace("pub fn pair(", "#[inline(never)]\npub fn pair("),
            "#[inline(never)]\n" + (HERE/"paired.cairo").read_text(), """
const R: u128 = 0x10000000000000000;

#[inline(never)]
fn odd(x: u64, y: u32, z: u16) -> (u128, u128, u128) {
    (u128_byte_reverse(x.into()) / R, u128_byte_reverse(y.into()) / R,
     u128_byte_reverse(z.into()) / R)
}
#[inline(never)]
fn repeated(x: u64) -> (u128, u128) {
    (u128_byte_reverse(x.into()) / R, u128_byte_reverse(x.into()) / R)
}
#[inline(never)]
fn effects(x: u64, y: u64, ref log: Array<u128>) {
    log.append(u128_byte_reverse(x.into()) / R);
    log.append(u128_byte_reverse(y.into()) / R);
}
#[inline(never)]
fn raw(x: u64, y: u64) -> (u128, u128, u128) {
    let v = u128_byte_reverse(x.into());
    (v / R, u128_byte_reverse(y.into()) / R, v)
}
#[inline(never)]
fn dependent(x: u64) -> u128 {
    let y: u64 = (u128_byte_reverse(x.into()) / R).try_into().unwrap();
    u128_byte_reverse(y.into()) / R
}
#[inline(never)]
fn wide(x: u64, y: u128) -> (u128, u128) {
    (u128_byte_reverse(x.into()) / R, u128_byte_reverse(y) / R)
}
#[inline(never)]
fn divisor(x: u64, y: u64) -> (u128, u128) {
    (u128_byte_reverse(x.into()) / R, u128_byte_reverse(y.into()) / (R+1))
}
"""]
    rng = random.Random(7253)
    vectors = [(0, R-1), (R-1, 0), (R-1, R-1), (1, 1<<63),
               (0x0102030405060708, 0x1122334455667788)]
    vectors += [(1<<i, 1<<(63-i)) for i in range(64)]
    vectors += [(rng.randrange(R), rng.randrange(R)) for _ in range(27)]

    def rev(n):
        return int.from_bytes(n.to_bytes(8, "little"), "big")

    tests = {}
    for x, y in vectors:
        a, b = rev(x), rev(y)
        s, t = y % 2**32, x % 2**16
        for name, expression in {
            "paired": f"paired({x},{y}) == ({a},0,{b},0)",
            "pair": f"pair({x},{y}) == {(divmod(a, 2**32), divmod(b, 2**32))}",
            "odd": f"odd({x},{s},{t}) == ({a},{rev(s)},{rev(t)})",
            "repeated": f"repeated({x}) == ({a},{a})",
            "raw": f"raw({x},{y}) == ({a},{b},{a*R})",
            "dependent": f"dependent({x}) == {x}",
            "wide": f"wide({x},{y*R+x}) == ({a},{a})",
            "divisor": f"divisor({x},{y}) == ({a},{b*R//(R+1)})",
        }.items():
            tests.setdefault(name, []).append(f"assert!({expression});")
        tests.setdefault("effects", []).append(
            f"let mut log = array![]; effects({x},{y},ref log); assert!(log == array![{a},{b}]);")
    for name, statements in tests.items():
        code += [f"#[test]\nfn test_{name}() {{", *statements, "}"]
    return "\n".join(code)+"\n"


bench.source = source
if __name__ == "__main__":
    bench.main()
