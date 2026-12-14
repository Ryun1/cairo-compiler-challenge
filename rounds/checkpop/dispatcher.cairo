#[starknet::interface]
pub trait IActivity<T> {
    fn scan(self: @T, rows: Span<u64>) -> (u128, u128);
    fn latest(self: @T, rows: Span<u64>, max_id: u64) -> Option<u64>;
    fn locate(self: @T, rows: Span<u64>, id: u64) -> Span<u64>;
    fn first(self: @T, rows: Span<u64>) -> Option<u64>;
}

#[starknet::contract]
mod feed {
    #[storage]
    struct Storage {}

    #[abi(embed_v0)]
    impl Activity of super::IActivity<ContractState> {
        fn scan(self: @ContractState, rows: Span<u64>) -> (u128, u128) {
            super::scan(rows)
        }

        fn latest(self: @ContractState, rows: Span<u64>, max_id: u64) -> Option<u64> {
            super::latest(rows, max_id)
        }

        fn locate(self: @ContractState, rows: Span<u64>, id: u64) -> Span<u64> {
            super::locate(rows, id)
        }

        fn first(self: @ContractState, rows: Span<u64>) -> Option<u64> {
            super::first(rows)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{IActivityDispatcherTrait, IActivityLibraryDispatcher, check, feed, input};

    fn contract() -> IActivityLibraryDispatcher {
        IActivityLibraryDispatcher { class_hash: feed::TEST_CLASS_HASH }
    }

    #[test]
    fn empty() {
        assert!(contract().first(input(0)).is_none());
    }

    #[test]
    fn singleton() {
        assert!(contract().first(input(1)) == Some(0));
    }

    #[test]
    fn totals() {
        assert!(contract().scan(input(1024)) == (261632, 262144));
    }

    #[test]
    fn historical() {
        assert!(contract().latest(input(1024), 12) == Some(12));
    }

    #[test]
    fn recent() {
        assert!(contract().latest(input(1024), 1023) == Some(1023));
    }

    #[test]
    fn absent() {
        assert!(contract().latest(input(1024).slice(1, 1023), 0).is_none());
    }

    #[test]
    fn previous() {
        check(contract().locate(input(1024), 895), 896, 128);
    }

    #[test]
    fn unknown() {
        assert!(contract().locate(input(1024), 1024).is_empty());
    }
}
