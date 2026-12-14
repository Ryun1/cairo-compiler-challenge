#[derive(Copy, Drop, Serde, PartialEq)]
pub struct Wide {
    pub market: u64,
    pub epoch: u64,
    pub quantity: u64,
    pub price: u128,
}

#[inline(never)]
fn normalized(ref data: Span<felt252>) -> Option<(u8, u32, u16, u64)> {
    let w: Wide = Serde::deserialize(ref data)?;
    Some((w.market.try_into()?, w.epoch.try_into()?, w.quantity.try_into()?, w.price.try_into()?))
}

#[starknet::interface]
trait IAudit<T> {
    fn unchanged(self: @T, raw: Span<felt252>) -> Option<Wide>;
    fn inspect(self: @T, raw: Span<felt252>) -> (Option<(u8, u32, u16, u64)>, usize);
}

#[starknet::contract]
mod audit {
    use super::Wide;

    #[storage]
    struct Storage {}

    #[abi(embed_v0)]
    impl Inspect of super::IAudit<ContractState> {
        fn unchanged(self: @ContractState, mut raw: Span<felt252>) -> Option<Wide> {
            Serde::deserialize(ref raw)
        }

        fn inspect(
            self: @ContractState, mut raw: Span<felt252>,
        ) -> (Option<(u8, u32, u16, u64)>, usize) {
            let value = super::normalized(ref raw);
            (value, raw.len())
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{IAuditDispatcherTrait, IAuditLibraryDispatcher, Wide, audit};

    fn contract() -> IAuditLibraryDispatcher {
        IAuditLibraryDispatcher { class_hash: audit::TEST_CLASS_HASH }
    }

    #[test]
    fn valid() {
        let wide = Wide { market: 256, epoch: 0, quantity: 3, price: 0x10000000000000000 };
        assert!(contract().unchanged(array![256, 0, 3, 0x10000000000000000].span()) == Some(wide));
    }

    #[test]
    fn early() {
        assert!(contract().inspect(array![-1, 1, 2, 3, 4].span()) == (None, 4));
    }

    #[test]
    fn later() {
        assert!(contract().inspect(array![256, 1, 2, 3, 4].span()) == (None, 1));
    }

    #[test]
    fn short() {
        assert!(contract().unchanged(array![1, 2, 3].span()).is_none());
    }
}
