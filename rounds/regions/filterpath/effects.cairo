#[inline(never)]
fn until(xs: Span<u32>, limit: u32, stop: u32) -> (Array<u32>, u32) {
    let mut i = 0;
    let mut out = array![];
    while i < xs.len() {
        let x = *xs.at(i);
        if x == stop { break; };
        assert(x != 99, 'value');
        if x < limit {
            out.append(i);
        };
        i += 1;
    };
    (out, i)
}
#[test]
fn early() { assert!(until(array![99,1,2].span(),5,99)==(array![],0)); }
#[test]
fn middle() { assert!(until(array![9,2,3,1,7,99].span(),4,7)==(array![1,2,3],4)); }
#[test]
#[should_panic(expected: ('value',))]
fn error_before_stop() { until(array![2,3,99,8].span(),5,8); }

#[inline(never)]
fn zip(xs: Span<u32>, ys: Span<u32>, limit: u32) -> Array<u32> {
    let mut i = 0;
    let mut out = array![];
    while i < xs.len() {
        let x = *xs.at(i);
        assert(x != 99, 'value');
        let y = *ys.at(i);
        assert(y != 98, 'other');
        if x < limit {
            out.append(y);
        };
        i += 1;
    };
    out
}
#[test]
fn alias() {
    let xs = array![5,3,4,2,1].span();
    assert!(zip(xs,xs,4)==array![3,2,1]);
}
#[test]
fn values() {
    assert!(zip(array![5,3,4,2,1].span(),array![3,15,8,6,0].span(),4)==array![15,6,0]);
}
#[test]
#[should_panic(expected: ('value',))]
fn first_failure() { zip(array![1,3,99].span(),array![7,8].span(),3); }
#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn first_missing() { zip(array![1,3,99].span(),array![7].span(),3); }
#[test]
#[should_panic(expected: ('other',))]
fn first_other() { zip(array![1,3,99].span(),array![7,98].span(),3); }

#[inline(never)]
fn write(mut entries: Span<u32>, mut i: u32, limit: u32) -> Array<u32> {
    let mut out = array![];
    loop {
        let Some(p) = entries.pop_front() else { break; };
        let x = *p;
        assert(x != 99, 'audit');
        if x < limit {
            out.append(i);
        };
        i += 1;
    };
    out
}
#[test]
fn last_valid() {
    assert!(write(array![0,5,2,3].span(),0xfffffffb,4)==array![0xfffffffb,0xfffffffd,0xfffffffe]);
}
#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn last_kept() { write(array![0,5,2,3].span(),0xfffffffc,4); }
#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn last_rejected() { write(array![0,5,2,4].span(),0xfffffffc,4); }
#[test]
#[should_panic(expected: ('audit',))]
fn last_audit() { write(array![0,5,2,99].span(),0xfffffffc,4); }
#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn tick_before_audit() { write(array![0,5,2,4,99].span(),0xfffffffc,4); }
