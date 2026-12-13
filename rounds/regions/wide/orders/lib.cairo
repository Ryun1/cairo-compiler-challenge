#[derive(Copy, Drop, Serde)]
pub struct Payment {
    merchant: u128,
    platform_fee: u16,
    carrier: u64,
    dispatch_fee: u8,
}

#[starknet::interface]
pub trait ISettlement<T> {
    fn post(ref self: T, items: Span<Payment>) -> u128;
    fn balance(self: @T) -> u128;
}

#[starknet::contract]
mod settlement {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};
    use super::Payment;

    #[storage]
    struct Storage {
        due: u128,
    }

    #[abi(embed_v0)]
    impl Settlement of super::ISettlement<ContractState> {
        fn post(ref self: ContractState, items: Span<Payment>) -> u128 {
            let mut due = self.due.read();
            for item in items {
                let Payment { merchant, platform_fee, carrier, dispatch_fee } = *item;
                let total = merchant + platform_fee.into() + carrier.into() + dispatch_fee.into();
                due += total;
            }
            self.due.write(due);
            due
        }

        fn balance(self: @ContractState) -> u128 {
            self.due.read()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{Payment, ISettlementDispatcherTrait, ISettlementLibraryDispatcher, settlement};

    fn run(count: u32, expected: u128) {
        let contract = ISettlementLibraryDispatcher { class_hash: settlement::TEST_CLASS_HASH };
        let first = Payment { merchant: 200, platform_fee: 3, carrier: 20, dispatch_fee: 7 };
        assert!(contract.post(array![first].span()) == 230);
        let mut items = array![];
        for i in 0..count {
            items.append(Payment { merchant: i.into(), platform_fee: 25, carrier: 10, dispatch_fee: 5 });
        }
        assert!(contract.post(items.span()) == expected);
        assert!(contract.balance() == expected);
    }

    #[test]
    fn empty() { run(0, 230); }

    #[test]
    fn one() { run(1, 270); }

    #[test]
    fn batch() { run(64, 4806); }

    #[test]
    fn ceiling() {
        let contract = ISettlementLibraryDispatcher { class_hash: settlement::TEST_CLASS_HASH };
        let item = Payment {
            merchant: 340282366920938463463374607431768211449, platform_fee: 1, carrier: 2, dispatch_fee: 3,
        };
        assert!(contract.post(array![item].span()) == 340282366920938463463374607431768211455);
        assert!(contract.balance() == 340282366920938463463374607431768211455);
    }
}
