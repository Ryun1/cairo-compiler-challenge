#[starknet::interface]
pub trait IActivity<T> {
    fn scan(self: @T, rows: Span<u64>) -> (u128, u128);
    fn interior(self: @T, rows: Span<u64>, trim: u32) -> Span<u64>;
    fn recent(self: @T, rows: Span<u64>, skip: u32) -> Span<u64>;
    fn previous(self: @T, rows: Span<u64>, omit: u32) -> Span<u64>;
    fn first(self: @T, rows: Span<u64>) -> (u64, Span<u64>);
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

        fn interior(self: @ContractState, rows: Span<u64>, trim: u32) -> Span<u64> {
            super::interior(rows, trim)
        }

        fn recent(self: @ContractState, rows: Span<u64>, skip: u32) -> Span<u64> {
            super::recent(rows, skip)
        }

        fn previous(self: @ContractState, rows: Span<u64>, omit: u32) -> Span<u64> {
            super::previous(rows, omit)
        }

        fn first(self: @ContractState, rows: Span<u64>) -> (u64, Span<u64>) {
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
        assert!(contract().scan(input(0)) == (0, 0));
    }

    #[test]
    fn singleton() {
        let (x, rest) = contract().first(input(1));
        assert!(x == 0 && rest.is_empty());
    }

    #[test]
    fn totals() {
        assert!(contract().scan(input(1024)) == (261632, 262144));
    }

    #[test]
    fn mixed() {
        check(contract().interior(input(1024), 448), 448, 128);
    }

    #[test]
    fn expired() {
        check(contract().recent(input(1024), 896), 896, 128);
    }

    #[test]
    fn historical() {
        check(contract().previous(input(1024), 896), 0, 128);
    }

    #[test]
    fn exhausted() {
        assert!(contract().interior(input(256), 128).is_empty());
    }

    #[test]
    fn checked() {
        let (x, rest) = contract().first(input(16));
        assert!(x == 0);
        check(rest, 1, 15);
    }
}
