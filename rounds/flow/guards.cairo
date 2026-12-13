// The validation path may observe the same constraint again in a helper.
#[inline(never)]
pub fn checked(x: u128) -> (Option<u32>, Option<u32>) {
    let first: Option<u32> = x.try_into();
    match first {
        Some(value) => (Some(value), x.try_into()),
        None => (None, x.try_into()),
    }
}

#[inline(never)]
pub fn compare(a: u32, b: u32) -> u32 {
    if a == b {
        if b == a { 10 } else { 20 }
    } else if b == a { 30 } else { 40 }
}

#[inline(never)]
pub fn divided(a: felt252, b: felt252) -> (felt252, felt252) {
    let Some(d) = b.try_into() else { return (0, 0); };
    let Some(e) = b.try_into() else { return (1, 1); };
    (core::felt252_div(a, d), core::felt252_div(a, e))
}

#[inline(never)]
pub fn different(x: u128) -> (Option<u8>, Option<u32>) {
    let first: Option<u8> = x.try_into();
    match first {
        Some(value) => (Some(value), x.try_into()),
        None => (None, x.try_into()),
    }
}

#[inline(never)]
pub fn joined(a: u32, b: u32, c: u32) -> (u32, u32, u32) {
    let first = if a == b { 1 } else { 2 };
    let second = if a == b { 3 } else { 4 };
    let third = if a == c { 5 } else { 6 };
    (first, second, third)
}

#[cfg(test)]
mod tests {
    use super::{checked, compare, divided, different, joined};

    #[test]
    fn cast() {
        assert!(checked(4294967295) == (Some(4294967295), Some(4294967295)));
        assert!(checked(4294967296) == (None, None));
    }

    #[test]
    fn comparisons() {
        assert!(compare(1, 2) == 40);
        assert!(compare(2, 2) == 10);
    }

    #[test]
    fn nonzero() {
        assert!(divided(100, 0) == (0, 0));
        assert!(divided(100, 4) == (25, 25));
    }

    #[test]
    fn different_types() {
        assert!(different(42) == (Some(42), Some(42)));
        assert!(different(256) == (None, Some(256)));
        assert!(different(4294967296) == (None, None));
    }

    #[test]
    fn not_dominated() {
        assert!(joined(1, 1, 2) == (1, 3, 6));
        assert!(joined(1, 2, 1) == (2, 4, 5));
        assert!(joined(1, 2, 2) == (2, 4, 6));
    }
}
