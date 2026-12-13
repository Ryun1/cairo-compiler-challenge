#[inline(never)]
fn changes(mut i: u32, amount: i32, stop: u32) -> i64 {
    let mut total = 0_i64;
    while i != stop {
        let term: i64 = amount.into();
        total += term;
        i += 1;
    };
    total
}

#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn fail_first_tick() { changes(0xffffffff, -2147483648, 0); }
#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn fail_late_tick() { changes(0xfffffffa, -2147483648, 0); }
#[test]
fn final_tick() { assert!(changes(0xfffffffa, -2147483648, 0xffffffff) == -10737418240); }

#[inline(never)]
fn audit(xs: Span<i32>, ref history: Array<i32>, stop: u32) -> (i64, u32) {
    let mut total = 0_i64;
    let mut i = 0;
    while i < xs.len() {
        let item = *xs.at(i);
        history.append(item);
        total += item.into();
        assert(i != stop, 'audit stopped');
        i += 1;
    };
    (total, i)
}
#[test]
fn ordered_writes() {
    let mut history = array![];
    let xs = array![0, -2, -4, 12, -5, 6, -1, -8];
    assert!(audit(xs.span(), ref history, 8) == (-2, 8));
    assert!(history == xs);
}
#[test]
#[should_panic(expected: ('audit stopped',))]
fn stop_after_update() {
    let mut history = array![];
    audit(array![1,-2,3,-4,5].span(),ref history,3);
}

#[inline(never)]
fn partial(mut i: u32, amount: i32, stop: u32) -> i64 {
    let mut total = 0_i64;
    while i != 0 {
        let x:i64 = amount.into();
        total += x;
        assert(i != stop, 'audit stopped');
        i += 1;
    };
    total
}
#[test]
#[should_panic(expected: ('audit stopped',))]
fn before_failure() { partial(0xfffffffa, -2147483648, 0xffffffff); }
#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn after_failure() { partial(0xfffffffa, 2147483647, 0); }
#[test]
fn empty() { assert!(partial(0,-1,0)==0); }
