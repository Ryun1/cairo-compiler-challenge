#[inline(never)]
fn observed(xs: Span<i32>, ref out: Array<i64>) -> i64 {
    let mut i = 0;
    let mut total = 0_i64;
    while i < xs.len() {
        let x: i64 = (*xs.at(i)).into();
        total += x;
        out.append(total);
        i += 1;
    };
    total
}
#[test]
fn prefixes() {
    let mut out = array![];
    assert!(observed(array![-2147483648,2147483647,1].span(),ref out) == 0);
    assert!(out == array![-2147483648_i64,-1,0]);
}

#[inline(never)]
fn initial(xs: Span<i32>, mut total: i64) -> i64 {
    let mut i = 0;
    while i < xs.len() {
        let x: i64 = (*xs.at(i)).into();
        total += x;
        i += 1;
    };
    total
}
#[test]
#[should_panic(expected: ('i64_add Overflow',))]
fn before_cancel() { initial(array![1,-1].span(),9223372036854775807); }
#[test]
#[should_panic(expected: ('i64_add Underflow',))]
fn under_before_cancel() { initial(array![-1,1].span(),-9223372036854775808); }

#[inline(never)]
fn repeated(xs: Span<i32>, mut n: u32) -> i64 {
    let mut i = 0;
    let mut total = 0_i64;
    while i < xs.len() {
        let x: i64 = (*xs.at(i)).into();
        total += x;
        if n>0 { n-=1; continue; };
        i += 1;
    };
    total
}
#[test]
fn skipped() { assert!(repeated(array![-2,7,5].span(),8) == -6); }

#[inline(never)]
fn noncommuting(xs: Span<i16>) -> i64 {
    let mut i = 0;
    let mut total = 0_i64;
    while i < xs.len() {
        let x: i64 = (*xs.at(i)).into();
        total = x - total;
        i += 1;
    };
    total
}
#[test]
fn wrong_order() { assert!(noncommuting(array![-3,4,5].span()) == -2); }

#[inline(never)]
fn checked_tick(mut i: u8, value: i16, stop: u8) -> i64 {
    let mut total = 0_i64;
    loop {
        let x: i64 = value.into();
        total += x;
        assert(i != stop, 'event failure');
        i += 1;
        if i == 127 { break; };
    };
    total
}
#[test]
#[should_panic(expected: ('event failure',))]
fn before_tick() { checked_tick(251,-9,255); }
#[test]
#[should_panic(expected: ('u8_add Overflow',))]
fn tick_overflow() { checked_tick(251,-9,250); }
#[test]
fn count_only() { assert!(checked_tick(0,-9,250) == -1143); }

#[test]
fn opposing_minima() {
    let lo = -9223372036854775808_i64;
    let x = array![lo,lo,lo,lo];
    let y = array![-2147483648_i32,2147483647,1,0];
    assert!(indexed_balance(x.span(),y.span()) == 0);
    assert!(indexed_deduct(x.span(),y.span()) == 0);
}
#[test]
fn alias() {
    let x = array![-2147483648_i32,2147483647,1,0];
    assert!(indexed_charge(x.span(),x.span()) == 9223372032559808514);
}
#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn missing_second() { indexed_balance(array![-2,3,4].span(),array![8,-9].span()); }

#[test]
#[should_panic(expected: ('i128_add Overflow',))]
fn overflow_before_missing() {
    let lo = -9223372036854775808_i64;
    indexed_large_product(array![lo,lo,1].span(),array![lo,lo].span());
}
#[test]
#[should_panic(expected: ('i128_add Underflow',))]
fn underflow_before_missing() {
    let lo = -9223372036854775808_i64;
    let hi = 9223372036854775807_i64;
    indexed_large_product(array![lo,lo,lo,1].span(),array![hi,hi,hi].span());
}
#[test]
#[should_panic(expected: ('i128_sub Underflow',))]
fn debit_underflow_before_missing() {
    let lo = -9223372036854775808_i64;
    indexed_large_debit(array![lo,lo,1,1].span(),array![lo,lo,1].span());
}
#[test]
#[should_panic(expected: ('i128_sub Overflow',))]
fn debit_overflow_before_missing() {
    let lo = -9223372036854775808_i64;
    let hi = 9223372036854775807_i64;
    indexed_large_debit(array![lo,lo,lo,1].span(),array![hi,hi,hi].span());
}
