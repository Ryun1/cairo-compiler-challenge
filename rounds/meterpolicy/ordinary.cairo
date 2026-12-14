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
fn gas_reserve_create(amount: u128) -> bool {
    amount != 0
}

// This function is unreferenced by both entry and test.
pub fn unrelated() -> u128 {
    core::testing::get_available_gas()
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
            if super::gas_reserve_create(amount) { quantity } else { 0 }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{ITradeDispatcherTrait,ITradeLibraryDispatcher,trade};
    fn contract() -> ITradeLibraryDispatcher {
        ITradeLibraryDispatcher { class_hash: trade::TEST_CLASS_HASH }
    }

    #[test]
    #[available_gas(1000000)]
    fn observe() {
        let quantity = contract().fill(array![7, 8, 9].span(), 914000);
        if quantity != 9 { core::panic_with_felt252(quantity.into()); }
    }
}
