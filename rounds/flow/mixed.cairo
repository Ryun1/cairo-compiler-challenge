use core::num::traits::WideMul;
// Compact amounts with an exact sentinel at the end of the range.
#[inline(never)]
pub fn select(a: u8, b: u16, small: bool, sentinel: bool) -> Option<u16> {
    let raw: u128 = if sentinel { 65535 } else if small { a.into() } else { b.into() };
    raw.try_into()
}

#[inline(never)]
pub fn invalid(a: u8, b: u16, small: bool, sentinel: bool) -> Option<u16> {
    let raw: u128 = if sentinel { 65536 } else if small { a.into() } else { b.into() };
    raw.try_into()
}

#[inline(never)]
pub fn escaping(a: u8, b: u16, small: bool, sentinel: bool) -> (u128, Option<u16>) {
    let x: u128 = if small { a.into() } else { b.into() };
    let raw = if sentinel { 65535 } else { x };
    (x, raw.try_into())
}

#[inline(never)]
pub fn weighted(rate: u32, hours: u32, qty: u32, first: bool) -> (u64, u64) {
    let (price, cost) = if first {
        (rate, WideMul::wide_mul(rate, qty))
    } else {
        (hours, WideMul::wide_mul(qty, hours))
    };
    (cost, WideMul::wide_mul(price, qty))
}

#[inline(never)]
pub fn normalized(value: felt252, d: NonZero<felt252>) -> (felt252, felt252) {
    (core::felt252_div(value, d), core::felt252_div(value, d))
}

#[inline(never)]
pub fn signed(a: i16, b: i16) -> (i32, i32) {
    (WideMul::wide_mul(a, b), WideMul::wide_mul(b, a))
}

#[cfg(test)]
mod tests {
    use super::{select, invalid, escaping, weighted, normalized, signed};

    #[test]
    fn nested() {
        let mut total = 0_u32;
        for i in 0..128_u16 {
            let value = select(5, i, i < 32, i == 127).unwrap();
            total += value.into();
        };
        assert!(total == 73200);
    }

    #[test]
    fn boundary() {
        assert!(select(0, 0, false, true) == Some(65535));
        assert!(invalid(255, 65535, false, true) == None);
        assert!(invalid(255, 65535, true, false) == Some(255));
        assert!(invalid(255, 65535, false, false) == Some(65535));
    }

    #[test]
    fn escape() {
        assert!(escaping(3, 7, true, true) == (3, Some(65535)));
        assert!(escaping(3, 7, false, false) == (7, Some(7)));
    }

    #[test]
    fn different_width() {
        assert!(weighted(4294967295, 2, 4294967295, true) == (18446744065119617025, 18446744065119617025));
        assert!(weighted(1, 2, 15, false) == (30, 30));
        assert!(signed(-32768, 32767) == (-1073709056, -1073709056));
    }

    #[test]
    fn divisor() {
        assert!(normalized(24, 3.try_into().unwrap()) == (8, 8));
        assert!(normalized(-35, 5.try_into().unwrap()) == (-7, -7));
    }
}
