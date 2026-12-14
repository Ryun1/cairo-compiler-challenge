#[derive(Copy, Drop, Serde)]
pub struct Payment {
    principal: u8,
    fee: u8,
    tip: u8,
}

#[starknet::interface]
pub trait ILedger<T> {
    fn settle(ref self: T, records: Span<Payment>) -> u128;
    fn total(self: @T) -> u128;
}

#[starknet::contract]
mod ledger {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};
    use super::Payment;

    #[storage]
    struct Storage {
        settled: u128,
    }

    #[abi(embed_v0)]
    impl Ledger of super::ILedger<ContractState> {
        fn settle(ref self: ContractState, records: Span<Payment>) -> u128 {
            let mut settled = self.settled.read();
            for record in records {
                let Payment { principal, fee, tip } = *record;
                let a: u128 = principal.into();
                let b: u128 = fee.into();
                let c: u128 = tip.into();
                // Reserve the principal and fee. Release the hold before
                // posting the final payment and adding the tip.
                let held = settled + a + b;
                let released = held - a - b;
                settled = released + b + c + a;
            }
            self.settled.write(settled);
            settled
        }

        fn total(self: @ContractState) -> u128 {
            self.settled.read()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{Payment, ILedgerDispatcherTrait, ILedgerLibraryDispatcher, ledger};

    fn run(n: u32, expected: u128) {
        let ledger = ILedgerLibraryDispatcher { class_hash: ledger::TEST_CLASS_HASH };
        let initial = Payment { principal: 255, fee: 255, tip: 255 };
        assert!(ledger.settle(array![initial].span()) == 765);
        let mut records = array![];
        for i in 0..n {
            let value: u8 = i.try_into().unwrap();
            records.append(Payment { principal: value, fee: 255 - value, tip: value });
        }
        assert!(ledger.settle(records.span()) == expected);
        assert!(ledger.total() == expected);
    }

    #[test]
    fn empty() {
        run(0, 765);
    }

    #[test]
    fn one() {
        run(1, 1020);
    }

    #[test]
    fn batch() {
        run(64, 19101);
    }

    #[test]
    fn large() {
        run(256, 98685);
    }

    #[test]
    fn single() {
        let ledger = ILedgerLibraryDispatcher { class_hash: ledger::TEST_CLASS_HASH };
        let row = Payment { principal: 0, fee: 0, tip: 0 };
        assert!(ledger.settle(array![row].span()) == 0);
        assert!(ledger.total() == 0);
    }
}
