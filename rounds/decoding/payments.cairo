#[derive(Copy, Drop, Serde)]
struct Payment {
    account: u32,
    principal: u64,
    fee: u16,
    credited: bool,
}

#[inline(never)]
pub fn report(mut data: Span<felt252>) -> (u128, u128) {
    let mut received = 0_u128;
    let mut fees = 0_u128;
    while !data.is_empty() {
        let p: Payment = Serde::deserialize(ref data).expect('invalid payment');
        if p.credited {
            received += p.principal.into();
            fees += p.fee.into();
        }
    };
    (received, fees)
}
