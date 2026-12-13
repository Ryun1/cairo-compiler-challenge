// Deliberately written as consumer code. No compiler intrinsics.
use core::dict::Felt252Dict;
#[feature("byte-span")]
use core::byte_array::ToByteSpanTrait;

#[inline(never)]
fn checksum(input: @ByteArray) -> u64 {
    let mut sum = 0_u64;
    for byte in input.span() {
        sum += byte.into();
    };
    sum
}

#[inline(never)]
fn indexed(input: Span<u32>) -> u64 {
    let mut i = 0;
    let mut sum = 0_u64;
    while i < input.len() {
        sum += (*input.at(i)).into();
        i += 1;
    };
    sum
}

#[inline(never)]
fn iterated(input: Span<u32>) -> u64 {
    let mut sum = 0_u64;
    for value in input {
        sum += (*value).into();
    };
    sum
}

#[inline(never)]
fn streaming(mut input: Span<u32>) -> u64 {
    let mut sum = 0_u64;
    while let Some(value) = input.pop_front() {
        sum += (*value).into();
    };
    sum
}

#[inline(never)]
fn histogram(input: Span<u32>) -> u32 {
    let mut counts: Felt252Dict<u32> = Default::default();
    let mut pairs = 0_u32;
    for v in input {
        let key: felt252 = (*v % 7).into();
        let previous = counts.get(key);
        counts.insert(key, previous + 1);
        pairs += previous;
    };
    pairs
}

#[derive(Copy, Drop, Serde)]
struct Record {
    code: u16,
    amount: u64,
    enabled: bool,
}

#[inline(never)]
fn records(mut raw: Span<felt252>) -> u128 {
    let mut total = 0_u128;
    while !raw.is_empty() {
        let r: Record = Serde::deserialize(ref raw).expect('bad record');
        if r.enabled { total += r.amount.into(); };
    };
    total
}

#[inline(never)]
fn invoice(items: Span<u32>, rate: u16) -> u128 {
    let mut total = 0_u128;
    for price in items {
        let subtotal: u128 = (*price).into();
        let tax = (subtotal * rate.into() + 9999) / 10000;
        total += subtotal + tax;
    };
    total
}

#[inline(never)]
fn batch_transfer(items: Span<u32>, initial: u256) -> (u256, u256) {
    let mut balance = initial;
    let mut spent = 0_u256;
    for amount in items {
        let v: u256 = (*amount).into();
        balance -= v;
        spent += v;
    };
    (balance,spent)
}

#[inline(never)]
fn filter(items: Span<u32>, limit: u32) -> Array<u8> {
    let mut result = array![];
    for item in items {
        if *item < limit {
            if let Some(b) = (*item).try_into() { result.append(b); };
        };
    };
    result
}

#[inline(never)]
fn prefix(items: Span<u32>) -> Array<u64> {
    let mut out = array![];
    let mut acc = 0_u64;
    for v in items {
        acc += (*v).into();
        out.append(acc);
    };
    out
}

#[inline(never)]
fn unpack(words: Span<u32>) -> u64 {
    let mut sum = 0_u64;
    for word in words {
        let x = *word;
        let (a, b) = (x / 256, x % 256);
        let (c, d) = (a / 256, a % 256);
        sum += c.into();
        sum += d.into();
        sum += b.into();
    };
    sum
}

#[inline(never)]
fn polynomial(xs: Span<felt252>, coeff: felt252) -> felt252 {
    let mut acc = 0;
    for x in xs { acc = acc * coeff + *x; };
    acc
}

#[inline(never)]
fn signed_change(values: Span<i32>) -> i64 {
    let mut sum = 0_i64;
    for x in values { sum += (*x).into(); };
    sum
}

#[inline(never)]
fn bin_search(xs: Span<u32>, needle: u32) -> Option<usize> {
    let mut lo = 0;
    let mut hi = xs.len();
    while lo < hi {
        let mid = lo + (hi - lo) / 2;
        let v = *xs.at(mid);
        if needle == v { return Some(mid); };
        if v < needle { lo = mid + 1; } else { hi = mid; };
    };
    None
}

#[test]
#[should_panic(expected: ('bad record',))]
fn truncated() { records(array![5, 1, 0, 7, 8].span()); }

#[test]
#[should_panic(expected: ('bad record',))]
fn bad_code() { records(array![65536, 1, 1].span()); }

#[test]
fn nonzero_flag() { assert!(records(array![2, 1, 2].span()) == 1); }
