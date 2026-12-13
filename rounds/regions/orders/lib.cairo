#[derive(Copy, Drop, Serde)]
pub struct Payment {
    merchant: u64,
    platform_fee: u16,
    carrier: u64,
    dispatch_fee: u8,
}

#[starknet::interface]
pub trait ISettlement<T> {
    fn post(ref self: T, items: Span<Payment>) -> u64;
    fn balance(self: @T) -> u64;
}

#[starknet::contract]
mod settlement {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};
    use super::Payment;

    #[storage]
    struct Storage {
        due: u64,
    }

    #[abi(embed_v0)]
    impl Settlement of super::ISettlement<ContractState> {
        fn post(ref self: ContractState, items: Span<Payment>) -> u64 {
            let mut due = self.due.read();
            for item in items {
                let Payment { merchant, platform_fee, carrier, dispatch_fee } = *item;
                let goods = merchant + platform_fee.into();
                let shipping = carrier + dispatch_fee.into();
                due += goods + shipping;
            }
            self.due.write(due);
            due
        }

        fn balance(self: @ContractState) -> u64 {
            self.due.read()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{Payment, ISettlementDispatcherTrait, ISettlementLibraryDispatcher, settlement};

    fn run(count: u32, expected: u64) {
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
            merchant: 18446744073709551609, platform_fee: 1, carrier: 2, dispatch_fee: 3,
        };
        assert!(contract.post(array![item].span()) == 18446744073709551615);
        assert!(contract.balance() == 18446744073709551615);
    }
}
