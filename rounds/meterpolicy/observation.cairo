#[derive(Copy, Drop, Serde)]
struct Wire {
    a: u64,
    b: u64,
    c: u64,
}


#[inline(never)]
fn measure(mut data: Span<felt252>) -> Option<(u8,u16,u32,u128)> {
   let wire: Wire = Serde::deserialize(ref data)?;
   let a: u8 = wire.a.try_into()?;
   let b: u16 = wire.b.try_into()?;
   let c: u32 = wire.c.try_into()?;
   Some((a,b,c,core::testing::get_available_gas()))
}

#[test]
#[available_gas(1000000)]
fn read() {
    let result = measure(array![7,8,9].span()).unwrap();
    assert!(result == (7,8,9,974510), "{}", result.3);
}
