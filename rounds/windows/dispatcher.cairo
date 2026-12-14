// The probe prepends the implementation and test utilities from reader.cairo.
#[starknet::interface]
pub trait IReader<T> {
    fn quote(self: @T, rows: Span<felt252>, asset: felt252, now: u64) -> Option<(u128, u128)>;
    fn list(self: @T, rows: Span<felt252>, owner: felt252) -> Array<Record>;
    fn first(self: @T, rows: Span<felt252>) -> Option<Record>;
}

#[starknet::contract]
mod feed {
    use super::{Record, optional, outgoing, total};

    #[storage]
    struct Storage {}

    #[abi(embed_v0)]
    impl Reader of super::IReader<ContractState> {
        fn quote(
            self: @ContractState, rows: Span<felt252>, asset: felt252, now: u64,
        ) -> Option<(u128, u128)> {
            total(rows, asset, now)
        }

        fn list(
            self: @ContractState, rows: Span<felt252>, owner: felt252,
        ) -> Array<Record> {
            outgoing(rows, owner)
        }

        fn first(self: @ContractState, rows: Span<felt252>) -> Option<Record> {
            optional(rows)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{IReaderDispatcherTrait, IReaderLibraryDispatcher, batch, check, feed, request};

    fn contract() -> IReaderLibraryDispatcher {
        IReaderLibraryDispatcher { class_hash: feed::TEST_CLASS_HASH }
    }

    #[test]
    fn empty() {
        assert!(contract().first(batch(0)).is_none());
    }

    #[test]
    fn first() {
        assert!(contract().first(batch(1)) == Some(request(0)));
    }

    #[test]
    fn extra() {
        assert!(contract().first(batch(3)) == Some(request(0)));
    }

    #[test]
    fn short_batch() {
        assert!(contract().quote(batch(8), 1, 500) == Some((80, 12)));
    }

    #[test]
    fn amounts() {
        assert!(contract().quote(batch(256), 1, 500) == Some((2560, 384)));
    }

    #[test]
    fn expired() {
        assert!(contract().quote(batch(256), 1, 501) == Some((0, 0)));
    }

    #[test]
    fn outgoing_records() {
        check(contract().list(batch(256), 0), 256);
    }

    #[test]
    fn incomplete() {
        assert!(contract().quote(batch(256).slice(0, 2047), 1, 500).is_none());
    }

    #[test]
    fn invalid_amount() {
        let input = array![0, 1, 1, -1, 3, 400, 1234, 1];
        assert!(contract().quote(input.span(), 1, 300).is_none());
    }
}
