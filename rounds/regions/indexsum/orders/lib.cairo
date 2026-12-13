#[starknet::interface]
pub trait ICart<T> {
    fn fund(ref self: T, amount: u128);
    fn order(ref self: T, unit_prices: Span<u32>, quantity: u16) -> u128;
    fn checkout(ref self: T, prices: Span<u64>, counts: Span<u32>) -> u128;
    fn statement(self: @T) -> (u128, u128);
}

#[starknet::contract]
mod cart {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};

    #[storage]
    struct Storage {
        credit: u128,
        last_order: u128,
    }

    #[abi(embed_v0)]
    impl Cart of super::ICart<ContractState> {
        fn fund(ref self: ContractState, amount: u128) {
            self.credit.write(self.credit.read() + amount);
        }

        fn order(ref self: ContractState, unit_prices: Span<u32>, quantity: u16) -> u128 {
            let mut i = 0;
            let mut total = 0_u128;
            while i < unit_prices.len() {
                let price: u128 = (*unit_prices.at(i)).into();
                let count: u128 = quantity.into();
                total += price * count;
                i += 1;
            };
            self.credit.write(self.credit.read() - total);
            self.last_order.write(total);
            total
        }

        fn checkout(ref self: ContractState, prices: Span<u64>, counts: Span<u32>) -> u128 {
            let mut i = 0;
            let mut total = 0_u128;
            while i < prices.len() {
                let price: u128 = (*prices.at(i)).into();
                let count: u128 = (*counts.at(i)).into();
                total += price * count;
                i += 1;
            };
            self.credit.write(self.credit.read() - total);
            self.last_order.write(total);
            total
        }

        fn statement(self: @ContractState) -> (u128, u128) {
            (self.credit.read(), self.last_order.read())
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{ICartDispatcherTrait, ICartLibraryDispatcher, cart};

    fn run(n: u32, expected: u128) {
        let contract = ICartLibraryDispatcher { class_hash: cart::TEST_CLASS_HASH };
        contract.fund(150000);
        let mut prices = array![];
        for i in 0..n {
            prices.append(i + 1);
        }
        assert!(contract.order(prices.span(), 4) == expected);
        assert!(contract.statement() == (150000 - expected, expected));
    }

    #[test]
    fn empty() { run(0, 0); }

    #[test]
    fn one() { run(1, 4); }

    #[test]
    fn batch_8() { run(8, 144); }

    #[test]
    fn batch_96() { run(96, 18624); }

    #[test]
    fn batch_256() { run(256, 131584); }

    #[test]
    fn heterogeneous() {
        let contract = ICartLibraryDispatcher { class_hash: cart::TEST_CLASS_HASH };
        contract.fund(500000);
        let mut prices = array![];
        let mut counts = array![];
        for i in 0..96_u32 {
            let k: u64 = i.into();
            prices.append(k + 1);
            counts.append(i + 2);
        }
        assert!(contract.checkout(prices.span(), counts.span()) == 304192);
        assert!(contract.statement() == (195808, 304192));
    }
}
