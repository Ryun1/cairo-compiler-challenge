#[starknet::interface]
pub trait IBook<T> {
    fn quote(self: @T, raw: Span<u32>, limit: u32) -> Option<(u128, usize)>;
    fn settle(self: @T, raw: Span<u32>, end: usize) -> Result<u128, usize>;
    fn balances(self: @T, raw: Span<felt252>, count: usize, market: felt252) -> Option<felt252>;
}

#[starknet::contract]
mod feed {
    #[storage]
    struct Storage {}

    #[abi(embed_v0)]
    impl Book of super::IBook<ContractState> {
        fn quote(self: @ContractState, raw: Span<u32>, limit: u32) -> Option<(u128, usize)> {
            super::quote(raw, limit)
        }
        fn settle(self: @ContractState, raw: Span<u32>, end: usize) -> Result<u128, usize> {
            super::settle(raw, end)
        }
        fn balances(self: @ContractState, raw: Span<felt252>, count: usize, market: felt252) -> Option<felt252> {
            super::balances(raw, count, market)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{IBookDispatcherTrait, IBookLibraryDispatcher, feed, offers, invoice, trades};

    fn contract() -> IBookLibraryDispatcher {
        IBookLibraryDispatcher { class_hash: feed::TEST_CLASS_HASH }
    }

    #[test]
    fn all() {
        assert!(contract().quote(offers(512), 512) == Some((262656, 1024)));
    }

    #[test]
    fn partial() {
        assert!(contract().quote(offers(512), 255) == Some((65280, 510)));
    }

    #[test]
    fn empty() {
        assert!(contract().quote(offers(0), 5) == Some((0, 0)));
    }

    #[test]
    fn truncated() {
        assert!(contract().quote(offers(512).slice(0, 1023), 512).is_none());
    }

    #[test]
    fn skip_last() {
        assert!(contract().quote(offers(512).slice(0, 1023), 511) == Some((261632, 1022)));
    }

    #[test]
    fn paid() {
        assert!(contract().settle(invoice(512), 1536) == Ok(263168));
    }

    #[test]
    fn missing() {
        assert!(contract().settle(invoice(512).slice(0, 1535), 1536) == Err(1535));
    }

    #[test]
    fn short() {
        assert!(contract().settle(invoice(2), 7) == Err(6));
    }

    #[test]
    fn filtered() {
        assert!(contract().balances(trades(512), 512, 0) == Some(130816));
    }

    #[test]
    fn late_failure() {
        assert!(contract().balances(trades(512).slice(0, 2047), 512, 0).is_none());
    }
}
