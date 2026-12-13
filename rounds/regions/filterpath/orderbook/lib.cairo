#[starknet::interface]
pub trait IOrderBook<T> {
    fn screen(ref self: T, quotes: Span<u32>, ceiling: u32) -> Array<u32>;
    fn accepted(self: @T) -> u64;
}

#[starknet::contract]
mod orderbook {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};

    #[storage]
    struct Storage {
        accepted: u64,
    }

    #[abi(embed_v0)]
    impl OrderBook of super::IOrderBook<ContractState> {
        fn screen(ref self: ContractState, quotes: Span<u32>, ceiling: u32) -> Array<u32> {
            let mut i = 0;
            let mut matches = array![];
            while i < quotes.len() {
                if *quotes.at(i) < ceiling {
                    matches.append(i);
                };
                i += 1;
            };
            self.accepted.write(self.accepted.read() + matches.len().into());
            matches
        }

        fn accepted(self: @ContractState) -> u64 {
            self.accepted.read()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{IOrderBookDispatcherTrait, IOrderBookLibraryDispatcher, orderbook};

    fn run(n: u32, ceiling: u32, first: u32) {
        let book = IOrderBookLibraryDispatcher { class_hash: orderbook::TEST_CLASS_HASH };
        let mut quotes = array![];
        for i in 0..n {
            quotes.append(n - i);
        }
        let orders = book.screen(quotes.span(), ceiling);
        assert!(orders.len() == n - first);
        for k in 0..orders.len() {
            assert!(*orders.at(k) == first + k);
        }
        assert!(book.accepted() == (n - first).into());
    }

    #[test]
    fn empty() { run(0, 0, 0); }
    #[test]
    fn skip_one() { run(1, 1, 1); }
    #[test]
    fn take_one() { run(1, 2, 0); }
    #[test]
    fn two() { run(2, 2, 1); }
    #[test]
    fn three() { run(3, 2, 2); }
    #[test]
    fn eight() { run(8, 4, 5); }
    #[test]
    fn small() { run(32, 9, 24); }
    #[test]
    fn batch() { run(96, 26, 71); }
    #[test]
    fn none() { run(96, 0, 96); }
    #[test]
    fn all() { run(96, 97, 0); }
    #[test]
    fn large() { run(256, 65, 192); }
}
