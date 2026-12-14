#[inline(never)]
fn parse(mut data: Span<felt252>) -> Option<(u8,u16,u32)> {
    let x: u64 = Serde::deserialize(ref data)?;
    let y: u64 = Serde::deserialize(ref data)?;
    let z: u64 = Serde::deserialize(ref data)?;
    let a: u8 = x.try_into()?;
    let b: u16 = y.try_into()?;
    let c: u32 = z.try_into()?;
    Some((a,b,c))
}

#[inline(never)]
fn inspect() -> u128 {
    let before = core::testing::get_available_gas();
    core::gas::withdraw_gas().unwrap();
    before
}

#[test]
#[available_gas(1000000)]
#[should_panic(expected: (0xed9ea,))]
fn boundary() {
    let result = parse(array![7,8,9].span()).unwrap();
    assert!(result == (7,8,9));
    core::panic_with_felt252(inspect().into());
}

#[test]
#[available_gas(1000000)]
#[should_panic(expected: (0xede9a,))]
fn local() {
    let result = parse(array![7,8,9].span()).unwrap();
    assert!(result == (7,8,9));
    core::panic_with_felt252(core::testing::get_unspent_gas().into());
}
