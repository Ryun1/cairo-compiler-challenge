// A tagged compact/extended amount, widened by the decoder before validation.
#[inline(never)]
pub fn decode(compact: u8, extended: u16, small: bool) -> u32 {
    let raw: u128 = if small { compact.into() } else { extended.into() };
    raw.try_into().unwrap()
}

#[inline(never)]
pub fn guarded(compact: u8, extended: u64, small: bool) -> Option<u32> {
    let raw: u128 = if small { compact.into() } else { extended.into() };
    raw.try_into()
}

// A line item quote and a redundant recomputation at the consistency check.
#[inline(never)]
pub fn quote(a: felt252, b: felt252, qty: felt252, domestic: bool) -> (felt252, felt252) {
    let (rate, value) = if domestic { (a, a * qty) } else { (b, qty * b) };
    (value, qty * rate)
}

#[inline(never)]
pub fn fixed(base: felt252, rate: felt252, units: felt252, count: u32) -> felt252 {
    let mut total = base;
    for _ in 0..count {
        total += rate * units;
    };
    total
}

#[inline(never)]
pub fn varying(mut rate: felt252, units: felt252, count: u32) -> felt252 {
    let mut total = 0;
    for i in 0..count {
        if i == 9 { break; }
        rate += 1;
        if i == 3 { continue; }
        total += rate * units;
    };
    total
}

#[cfg(test)]
mod tests {
    use super::{decode, guarded, quote, fixed, varying};

    #[test]
    fn amounts() {
        let mut total = 0_u32;
        for i in 0..128_u16 {
            total += decode(17, i, i < 64);
        };
        assert!(total == 7200);
        assert!(decode(255, 65535, false) == 65535);
    }

    #[test]
    fn overflow() {
        assert!(guarded(255, 4294967296, true) == Some(255));
        assert!(guarded(255, 4294967295, false) == Some(4294967295));
        assert!(guarded(255, 4294967296, false) == None);
    }

    #[test]
    fn invoice() {
        let mut total = 0;
        for i in 0..128_u32 {
            let (line, check) = quote(7, 11, i.into(), i < 64);
            assert!(line == check);
            total += line;
        };
        assert!(total == 81344);
    }

    #[test]
    fn recurring() {
        assert!(fixed(17, 13, 7, 128) == 11665);
    }

    #[test]
    fn empty() {
        assert!(fixed(17, 13, 7, 0) == 17);
    }

    #[test]
    fn early_exit() {
        assert!(varying(2, 3, 128) == 171);
    }
}
