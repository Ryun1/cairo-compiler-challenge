#[starknet::interface]
pub trait IEvents<T> {
    fn total(self: @T, raw: Span<felt252>, channel: u8) -> Option<u128>;
    fn first(self: @T, raw: Span<felt252>) -> Option<Receipt>;
    fn invoice(self: @T, rows: Span<(u128, u128)>) -> Option<u128>;
}

#[starknet::contract]
mod feed {
    use super::Receipt;

    #[storage]
    struct Storage {}

    #[abi(embed_v0)]
    impl Ledger of super::IEvents<ContractState> {
        fn total(self: @ContractState, raw: Span<felt252>, channel: u8) -> Option<u128> {
            super::total(raw, channel)
        }

        fn first(self: @ContractState, raw: Span<felt252>) -> Option<Receipt> {
            super::first(raw)
        }

        fn invoice(self: @ContractState, rows: Span<(u128, u128)>) -> Option<u128> {
            super::invoice(rows)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{IEventsDispatcherTrait, IEventsLibraryDispatcher, Receipt, feed, inputs, lines};

    fn contract() -> IEventsLibraryDispatcher {
        IEventsLibraryDispatcher { class_hash: feed::TEST_CLASS_HASH }
    }

    #[test]
    fn totals() {
        assert!(contract().total(inputs(512), 1) == Some(65536));
    }

    #[test]
    fn empty() {
        assert!(contract().first(inputs(0)).is_none());
    }

    #[test]
    fn singleton() {
        assert!(contract().first(inputs(1)) == Some(Receipt { channel: 0, epoch: 0, count: 2, amount: 1 }));
    }

    #[test]
    fn truncated() {
        assert!(contract().total(inputs(512).slice(0, 2047), 1).is_none());
    }

    #[test]
    fn channel() {
        assert!(contract().total(array![256, 0, 2, 123].span(), 0).is_none());
    }

    #[test]
    fn oversized() {
        assert!(contract().total(array![1, 0, 2, 0x10000000000000000].span(), 1).is_none());
    }

    #[test]
    fn hostile() {
        assert!(contract().total(array![1, -1, 2, 3].span(), 1).is_none());
    }

    #[test]
    fn maximum() {
        assert!(contract().total(array![255, 0xffffffff, 1, 0xffffffffffffffff].span(), 255) == Some(0xffffffffffffffff));
    }

    #[test]
    fn billed() {
        assert!(contract().invoice(lines(512, 512)) == Some(393984));
    }

    #[test]
    fn disputed() {
        assert!(contract().invoice(lines(512, 0x100000000)).is_none());
    }
}
