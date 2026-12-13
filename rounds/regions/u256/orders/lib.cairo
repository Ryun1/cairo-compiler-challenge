#[derive(Copy, Drop, Serde)]
pub struct Payment {
    merchant: u256,
    platform_fee: u256,
    carrier: u256,
    dispatch_fee: u256,
}

#[starknet::interface]
pub trait ISettlement<T> {
    fn post(ref self: T, items: Span<Payment>) -> u256;
    fn balance(self: @T) -> u256;
}

#[starknet::contract]
mod settlement {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};
    use super::Payment;

    #[storage]
    struct Storage {
        due: u256,
    }

    #[abi(embed_v0)]
    impl Settlement of super::ISettlement<ContractState> {
        fn post(ref self: ContractState, items: Span<Payment>) -> u256 {
            let mut due = self.due.read();
            for item in items {
                let Payment { merchant, platform_fee, carrier, dispatch_fee } = *item;
                let goods = merchant + platform_fee;
                let shipping = carrier + dispatch_fee;
                due += goods + shipping;
            }
            self.due.write(due);
            due
        }

        fn balance(self: @ContractState) -> u256 {
            self.due.read()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{Payment, ISettlementDispatcherTrait, ISettlementLibraryDispatcher, settlement};

    fn run(count: u32, expected: u256) {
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
    fn batch_carry() {
        let contract = ISettlementLibraryDispatcher { class_hash: settlement::TEST_CLASS_HASH };
        let first = Payment { merchant: 200, platform_fee: 3, carrier: 20, dispatch_fee: 7 };
        assert!(contract.post(array![first].span()) == 230);
        let each: u256 = 0xffffffffffffffffffffffffffffffff;
        let mut items = array![];
        for _ in 0..64_u32 {
            items.append(Payment { merchant: each, platform_fee: each, carrier: each, dispatch_fee: each });
        }
        let expected: u256 = 87112285931760246646623899502532662132710;
        assert!(contract.post(items.span()) == expected);
        assert!(contract.balance() == expected);
    }

    #[test]
    fn ceiling() {
        let contract = ISettlementLibraryDispatcher { class_hash: settlement::TEST_CLASS_HASH };
        let item = Payment {
            merchant: 115792089237316195423570985008687907853269984665640564039457584007913129639929, platform_fee: 1, carrier: 2, dispatch_fee: 3,
        };
        assert!(contract.post(array![item].span()) == 115792089237316195423570985008687907853269984665640564039457584007913129639935);
        assert!(contract.balance() == 115792089237316195423570985008687907853269984665640564039457584007913129639935);
    }
}
