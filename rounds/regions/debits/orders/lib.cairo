#[derive(Copy, Drop, Serde)]
pub struct Payment {
    merchant: u256,
    platform_fee: u256,
    carrier: u256,
    dispatch_fee: u256,
}

#[starknet::interface]
pub trait ISettlement<T> {
    fn fund(ref self: T, amount: u256);
    fn debit(ref self: T, items: Span<Payment>) -> u256;
    fn balance(self: @T) -> u256;
}

#[starknet::contract]
mod settlement {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};
    use super::Payment;

    #[storage]
    struct Storage {
        available: u256,
    }

    #[abi(embed_v0)]
    impl Settlement of super::ISettlement<ContractState> {
        fn fund(ref self: ContractState, amount: u256) {
            self.available.write(self.available.read() + amount);
        }

        fn debit(ref self: ContractState, items: Span<Payment>) -> u256 {
            let mut available = self.available.read();
            for item in items {
                let Payment { merchant, platform_fee, carrier, dispatch_fee } = *item;
                available = available - merchant - platform_fee - carrier - dispatch_fee;
            }
            self.available.write(available);
            available
        }

        fn balance(self: @ContractState) -> u256 {
            self.available.read()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{Payment, ISettlementDispatcherTrait, ISettlementLibraryDispatcher, settlement};

    fn run(count: u32, amount: u256, expected: u256) {
        let contract = ISettlementLibraryDispatcher { class_hash: settlement::TEST_CLASS_HASH };
        contract.fund(amount);
        let mut items = array![];
        for i in 0..count {
            items.append(Payment { merchant: i.into(), platform_fee: 25, carrier: 10, dispatch_fee: 5 });
        }
        assert!(contract.debit(items.span()) == expected);
        assert!(contract.balance() == expected);
    }

    #[test]
    fn empty() { run(0, 5000, 5000); }

    #[test]
    fn one() { run(1, 5000, 4960); }

    #[test]
    fn batch() { run(64, 5000, 424); }

    #[test]
    fn batch_borrow() {
        let contract = ISettlementLibraryDispatcher { class_hash: settlement::TEST_CLASS_HASH };
        contract.fund(u256 { low: 0, high: 256 });
        let each: u256 = 0xffffffffffffffffffffffffffffffff;
        let mut items = array![];
        for _ in 0..64_u32 {
            items.append(Payment { merchant: each, platform_fee: each, carrier: each, dispatch_fee: each });
        }
        assert!(contract.debit(items.span()) == 256);
        assert!(contract.balance() == 256);
    }

    #[test]
    fn drained() { run(64, 4576, 0); }
}
