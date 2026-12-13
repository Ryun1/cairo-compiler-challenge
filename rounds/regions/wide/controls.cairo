use core::num::traits::OverflowingAdd;

#[inline(never)]
fn payload(a: u128, b: u128, c: u128, d: u128) -> (u8, u128) {
    let (x, overflow) = a.overflowing_add(b);
    if overflow { return (1, x); }
    let (y, overflow) = c.overflowing_add(d);
    if overflow { return (2, y); }
    let (z, overflow) = x.overflowing_add(y);
    if overflow { return (3, z); }
    (0, z)
}

#[inline(never)]
fn effects(a: u128, b: u64, c: u64, ref log: Array<u64>) -> u128 {
    let (x, overflow) = a.overflowing_add(b.into());
    if overflow { return 77; }
    log.append(c);
    let (y, overflow) = x.overflowing_add(c.into());
    if overflow { return 77; }
    y
}

#[test]
fn observations() {
    let m = 0xffffffffffffffffffffffffffffffff;
    assert!(payload(m, 3, m, 4) == (1, 2));
    assert!(payload(120, 3, m, 8) == (2, 7));
    assert!(payload(120, 3, m, 0) == (3, 122));
    assert!(payload(120, 3, 100, 1) == (0, 224));
    let mut log = array![];
    assert!(effects(m, 3, 1, ref log) == 77);
    assert!(effects(m, 0, 1, ref log) == 77);
    assert!(effects(120, 3, 100, ref log) == 223);
    assert!(log == array![1, 100]);
}

#[inline(never)]
fn escape(a: u128, b: u64, c: u64) -> (u128, u128) {
    let partial = a + b.into();
    (partial, partial + c.into())
}

#[inline(never)]
fn split(a: u128, b: u64, c: u128, d: u64) -> (u128, u128) {
    (a + b.into(), c + d.into())
}

#[inline(never)]
fn difference(a: u128, b: u128, c: u128) -> u128 { a - (b - c) }

#[inline(never)]
fn opposite(a: i128, b: i128, c: i128) -> i128 { a + b + c }

#[test]
fn negative_controls() {
    assert!(escape(1, 2, 3) == (3, 6));
    assert!(split(1, 2, 3, 4) == (3, 7));
    assert!(difference(17, 9, 7) == 15);
    assert!(opposite(-9, 8, 7) == 6);
}

#[test]
#[should_panic(expected: ('u128_add Overflow',))]
fn first_root_overflow() { split(0xffffffffffffffffffffffffffffffff, 1, 0, 0); }

#[test]
#[should_panic(expected: ('u128_sub Overflow',))]
fn difference_overflow() { difference(3, 0, 1); }

#[test]
#[should_panic]
fn cancellation() { opposite(0x7fffffffffffffffffffffffffffffff, 1, -1); }

#[inline(never)]
fn product(a: u128, b: u64, c: u32, d: u16) -> u128 {
    a + b.into() + Into::<u32, u128>::into(c) * d.into()
}

#[inline(never)]
fn pivot(a: u128, b: u64, c: u8, d: u16) -> u128 {
    let first: u128 = b.into();
    let next: u128 = c.into();
    next + (first + a) + d.into()
}

#[test]
fn heterogeneous() {
    assert!(product(5, 2, 9, 4) == 43);
    assert!(pivot(42, 8, 3, 2) == 55);
}

#[test]
#[should_panic(expected: ('u128_add Overflow',))]
fn product_overflow() { product(0xffffffffffffffffffffffffffffffff, 0, 1, 1); }

#[test]
#[should_panic(expected: ('u128_add Overflow',))]
fn pivot_overflow() { pivot(0xffffffffffffffffffffffffffffffff, 1, 0, 0); }
