// Constant and variable components of a field-valued batch.
#[inline(never)]
pub fn batch(x: felt252, y: felt252, z: felt252, units: felt252, n: u32) -> felt252 {
    let mut total = 0;
    for i in 0..n {
        total += (z - x * y) * units + i.into();
    };
    total
}

#[inline(never)]
pub fn shared(x: felt252, y: felt252, z: felt252, n: u32) -> (felt252, felt252) {
    let mut total = 0;
    let mut product = 0;
    for _ in 0..n {
        let term = x * y;
        product += term;
        total += z - term;
    };
    (total, product)
}

#[inline(never)]
pub fn changing(x: felt252, y: felt252, mut z: felt252, units: felt252, n: u32) -> felt252 {
    let mut total = 0;
    for i in 0..n {
        if i == 4 {
            z += 3;
            continue;
        }
        if i == 9 { break; }
        total += (z - x * y) * units;
    };
    total
}

#[cfg(test)]
mod tests {
    use super::{batch, shared, changing};

    #[test]
    fn batch_128() {
        assert!(batch(3, 7, 25, 11, 128) == 13760);
    }
    #[test]
    fn empty_batch() {
        assert!(batch(3, 7, 25, 11, 0) == 0);
    }
    #[test]
    fn field_wrap() {
        assert!(batch(-1, 7, -9, 11, 1) == -22);
    }
    #[test]
    fn intermediate() {
        assert!(shared(3, 7, 25, 8) == (32, 168));
    }
    #[test]
    fn mutable_tail() {
        assert!(changing(3, 7, 25, 11, 128) == 484);
    }
}
