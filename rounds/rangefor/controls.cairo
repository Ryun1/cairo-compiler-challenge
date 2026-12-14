// No proof of the span length. Leave this as a control.
#[inline(never)]
fn custom(items: Span<i32>) -> i64 {
    let mut total = 0_i64;
    for x in items { total += (*x).into(); }
    total
}

#[test]
fn custom_cases() {
    assert!(custom(array![2147483647, -2147483648, 3].span()) == 2);
}

#[inline(never)]
fn replay(start: u32, end: u32, extra: u32) -> u64 {
    let mut sum = 0_u64;
    for i in start..end {
        sum += i.into();
        sum += extra.into();
    }
    sum
}

#[test]
fn prefixes_can_exceed_u64() {
    assert!(replay(4294967292,4294967295,4294967295) == 25769803764);
}

#[inline(never)]
fn consume(a: u32, b: u32, x: u128) -> u128 {
    let mut sum = 0_u128;
    for _ in a..b {
        sum += x;
    }
    sum
}

#[test]
#[should_panic(expected: ('u128_add Overflow',))]
fn second_update() {
    consume(5, 7, 340282366920938463463374607431768211455);
}
