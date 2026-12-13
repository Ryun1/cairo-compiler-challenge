"""Boundary, aliasing, element width, liveness and observable effects."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    code = ["""
#[inline(never)]
fn read(s: Span<u32>, i: usize) -> u32 {
    if i < s.len() { *s.at(i) } else { 17 }
}
#[inline(never)]
fn wide(s: Span<u256>, i: usize) -> u256 {
    if i < s.len() { *s.at(i) } else { 17 }
}
#[inline(never)]
fn inspect(s: Span<(u64,u64,u64)>, i: usize) -> (u64, u64, u64) {
    if i < s.len() { *s.at(i) } else { (17,18,19) }
}
#[inline(never)]
fn live_len(s: Span<u32>, i: usize) -> (u32,usize) {
    let n = s.len();
    if i < n { (*s.at(i),n) } else { (17,n) }
}
#[inline(never)]
fn another(s: Span<u32>, other: Span<u32>, i: usize) -> u32 {
    if i < s.len() { *other.at(i) } else { 17 }
}
#[inline(never)]
fn shifted(s: Span<u32>, i: usize, j: usize) -> u32 {
    if i < s.len() { *s.at(j) } else { 17 }
}
#[inline(never)]
fn checked(s: Span<u32>, i: usize, j: usize) -> u32 {
    if i < s.len() { **s.get(j).expect('wrong index') } else { 17 }
}
#[inline(never)]
fn side_effect(s: Span<u32>, i: usize) -> Array<u32> {
    let mut out = array![i];
    if i < s.len() {
        out.append(1);
        out.append(*s.at(i));
    } else {
        out.append(0);
    }
    out
}
#[inline(never)]
fn changed(mut s: Span<u32>, i: usize) -> u32 {
    if i < s.len() {
        let _ = s.pop_front();
        **s.get(i).expect('popped')
    } else { 17 }
}
#[inline(never)]
fn required(s: Span<u32>, i: usize) -> u32 {
    if i < s.len() { *s.at(i) } else { panic_with_felt252('bad index') }
}
#[test]
fn wrong_array() {
    assert!(another(array![].span(),array![7].span(),0) == 17);
    assert!(another(array![1].span(),array![7].span(),0) == 7);
}
#[test]
fn wrong_index() {
    assert!(shifted(array![1,2].span(),1,0) == 1);
    assert!(shifted(array![1,2].span(),2,0) == 17);
}
#[test]
#[should_panic(expected: ('wrong index',))]
fn shifted_failure() { checked(array![1,2].span(),0,2); }
#[test]
#[should_panic(expected: ('popped',))]
fn snapshot_change() { changed(array![1,2].span(),1); }
#[test]
#[should_panic(expected: ('bad index',))]
fn required_failure() { required(array![1].span(),1); }
#[test]
fn effects() {
    assert!(side_effect(array![4,9].span(),1)==array![1,1,9]);
    assert!(side_effect(array![4,9].span(),2)==array![2,0]);
}
"""]
    for offset, (data, i) in enumerate([([],0),([19],0),([19],1),([19,23,30],0),
                                        ([19,23,30],2),([19,23,30],3),([19,23,30],2**32-1)]):
        x = data[i] if i<len(data) else 17
        large = [2**128+v for v in data]
        triples = [(v,v+1,v+2) for v in data]
        for f, values, expected in (("read",data,x), ("live_len",data,(x,len(data))),
                                    ("wide",large,large[i] if i<len(data) else 17),
                                    ("inspect",triples,(x,x+1,x+2))):
            code.append(f"""#[test]
fn {f}_{offset}() {{ assert!({f}(array!{values}.span(),{i}) == {expected}); }}""")
    return "\n".join(code)+"\n"


bench.source = source
if __name__ == "__main__":
    bench.main()
