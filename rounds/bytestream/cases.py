"""Known-tag loop controls and both variants of a checked reducer."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'induction'))
import bench


def source():
    queued=(HERE/'queued.cairo').read_text()
    altered=queued[queued.index('#[inline(always)]'):].replace(
        'pick(', 'alter(').replace('queued(', 'altered(').replace(
        'return Some(value);','return Some(value + 1);')
    code=[queued,altered,(HERE/'checksum.cairo').read_text()]
    def test(name,s,panic=None):
        failure=f"#[should_panic(expected: ('{panic}',))]\n" if panic else ""
        code.append(f"#[test]\n{failure}fn {name}() {{ {s}; }}")
    for n in [0,1,2,8,16,31,32,63,96,310]:
        chars="".join(chr(65+i%26) for i in range(n))
        test(f"sum_{n}",f'let data: ByteArray = "{chars}"; assert!(checksum(@data)=={sum(map(ord,chars))})')
    for n in [0,1,2,8,16,32,96]:
        for m in [0,1,8,32,96]:
            left=[(i*163+1)%65535 for i in range(n)]
            right=[(i*137+45)%65536 for i in range(m)]
            args=f"array!{left}.span(), array!{right}.span(), 37"
            total=sum(left)+sum(right)+37
            test(f"both_{n}_{m}",f"assert!(queued({args})=={total})")
            test(f"map_{n}_{m}",f"assert!(altered({args})=={total+n})")
            if n+m:
                start=(2**64+37)-total
                test(f"overflow_{n}_{m}",f"queued(array!{left}.span(), array!{right}.span(), {start})",
                     "u64_add Overflow")
    test("fallback_unmodified","assert!(altered(array![].span(), array![65535].span(), 0)==65535)")
    test("transformed_overflow","altered(array![65535].span(), array![1].span(), 0)", "u16_add Overflow")
    return "\n".join(code)


if __name__=="__main__":
    bench.source=source
    bench.main()
