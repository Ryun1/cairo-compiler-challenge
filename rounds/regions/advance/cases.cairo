#[inline(never)]
fn indexed_polynomial(xs: Span<felt252>, scale: felt252) -> (felt252, u32) {
    let mut i = 0;
    let mut state = 0;
    while i < xs.len() {
        state = state * scale + *xs.at(i);
        i += 1;
    };
    (state, i)
}

#[inline(never)]
fn indexed_filter(xs: Span<u32>, limit: u32) -> Array<u32> {
    let mut i = 0;
    let mut out = array![];
    while i < xs.len() {
        let x = *xs.at(i);
        if x < limit {
            out.append(i);
        };
        i += 1;
    };
    out
}

#[derive(Copy, Drop)]
struct Record {
    code: u32,
    units: u32,
    tag: felt252,
}

#[inline(never)]
fn indexed_records(xs: Span<Record>) -> felt252 {
    let mut i = 0;
    let mut state = 0;
    while i < xs.len() {
        let row = *xs.at(i);
        let code: felt252 = row.code.into();
        let units: felt252 = row.units.into();
        state = (state + code) * units + row.tag;
        i += 1;
    };
    state
}

#[inline(never)]
fn indexed_diff(lhs: Span<u32>, rhs: Span<u32>) -> u32 {
    let mut i = 0;
    let mut x = 0;
    while i < lhs.len() {
        x = x ^ (*lhs.at(i) ^ *rhs.at(i));
        i += 1;
    };
    x
}

#[inline(never)]
fn indexed_search(xs: Span<u32>, key: u32) -> u32 {
    let mut i = 0;
    while i < xs.len() {
        if *xs.at(i) == key { break; };
        i += 1;
    };
    i
}

#[inline(never)]
fn indexed_checks(lhs: Span<u32>, rhs: Span<u32>, stop: u32) -> u32 {
    let mut i = 0;
    let mut x = 0;
    while i < lhs.len() {
        x = x ^ *lhs.at(i);
        assert(i != stop, 'left first');
        x = x ^ *rhs.at(i);
        i += 1;
    };
    x
}

#[test]
fn same_snapshot() {
    let xs = array![1, 2, 3, 4, 5, 6].span();
    assert!(indexed_diff(xs, xs) == 0);
}
#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn missing_second() { indexed_diff(array![1, 2, 3].span(), array![1, 2].span()); }
#[test]
#[should_panic(expected: ('left first',))]
fn earlier_assertion() { indexed_checks(array![1, 2, 3].span(), array![1, 2].span(), 2); }
#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn earlier_missing() { indexed_checks(array![1, 2, 3].span(), array![1].span(), 2); }
#[test]
fn first_empty() {
    assert!(indexed_checks(array![].span(), array![7].span(), 0) == 0);
}
#[test]
fn early_match() {
    assert!(indexed_search(array![1, 2, 3, 2, 2].span(), 2) == 1);
}

#[inline(never)]
fn indexed_start(xs: Span<u32>, mut i: u32) -> u32 {
    let mut x = 0;
    while i < xs.len() {
        x = x ^ *xs.at(i);
        i += 1;
    };
    x
}
#[test]
fn nonzero() { assert!(indexed_start(array![30, 7, 6, 9].span(), 1) == 8); }

#[inline(never)]
fn indexed_repeat(xs: Span<u32>, mut n: u32) -> u32 {
    let mut i = 0;
    let mut x = 0;
    while i < xs.len() {
        x = x ^ *xs.at(i);
        if n > 0 { n -= 1; continue; };
        i += 1;
    };
    x
}
#[test]
fn repeated_read() {
    assert!(indexed_repeat(array![3, 2, 1].span(), 3) == 3);
}

#[inline(never)]
fn indexed_observer(xs: Span<u32>) -> Array<u32> {
    let mut i = 0;
    let mut ys = array![];
    while i < xs.len() {
        let value = *xs.at(i);
        ys.append(value ^ *xs.at(0));
        i += 1;
    };
    ys
}
#[test]
fn extra_read() {
    assert!(indexed_observer(array![4, 2, 7, 6].span()) == array![0_u32, 6, 3, 2]);
}

#[inline(never)]
fn indexed_shifted(xs: Span<u32>, n: u32) -> u32 {
    let mut i = 0;
    let mut x = 0;
    while i < n {
        x = x ^ *xs.at(i + 1);
        i += 1;
    };
    x
}
#[test]
fn different_index() { assert!(indexed_shifted(array![30, 7, 6, 9].span(), 3) == 8); }

#[inline(never)]
fn indexed_sparse(xs: Span<u32>, n: u32) -> u32 {
    let mut i = 0;
    let mut x = 0;
    while i < n {
        if i != 2 { x = x ^ *xs.at(i); };
        i += 1;
    };
    x
}
#[test]
fn skipped_read() { assert!(indexed_sparse(array![30, 7, 6, 9].span(), 4) == 16); }
