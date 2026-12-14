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
fn covered(_amount: u128) -> bool {
    core::gas::withdraw_gas().is_some()
}

#[starknet::interface]
pub trait ITrade<T> {
    fn fill(self: @T, raw: Span<felt252>, amount: u128) -> u32;
}

#[starknet::contract]
mod trade {
    #[storage]
    struct Storage {}

    #[abi(embed_v0)]
    impl Trade of super::ITrade<ContractState> {
        fn fill(self: @ContractState, raw: Span<felt252>, amount: u128) -> u32 {
            let Some((_, _, quantity)) = super::parse(raw) else { return 0; };
            if super::covered(amount) { quantity } else { 0 }
        }
    }
}
