pub fn project() -> (u256, u256, u256, u32) {
    let first: felt252 = 0xffffffffffffffffffffffffffffffff;
    let next: felt252 = 0x100000000000000000000000000000005;
    let last: felt252 = -1;
    let radix: NonZero<u32> = 36;
    (first.into(), next.into(), last.into(), radix.into())
}
