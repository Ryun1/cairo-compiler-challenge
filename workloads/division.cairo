#[feature("bounded-int-utils")]
use core::internal::bounded_int::{BoundedInt, DivRemHelper, UnitInt, div_rem, upcast};

impl DivideByQ of DivRemHelper<u32, UnitInt<12289>> {
    type DivT = BoundedInt<0, 349496>;
    type RemT = BoundedInt<0, 12288>;
}

#[inline(never)]
pub fn reduce(x: u32) -> (u32, u16) {
    let (quotient, remainder) = div_rem::<u32, UnitInt<12289>>(x, 12289);
    (upcast(quotient), upcast(remainder))
}

#[cfg(test)]
mod tests {
    use super::reduce;

    #[test]
    fn boundaries() {
        assert!(reduce(0) == (0, 0));
        assert!(reduce(12288) == (0, 12288));
        assert!(reduce(12289) == (1, 0));
        assert!(reduce(4294967295) == (349496, 10951));
    }

    #[test]
    fn residue_chain() {
        let mut x = 17_u32;
        for _ in 0..256_u32 {
            let (_, r) = reduce(x * 65537 + 23);
            x = r.into();
        };
        assert!(x == 3017);
    }
}
