#[derive(Copy, Drop, Serde)]
pub struct Payment {
    principal: i16,
    fee: i16,
    tip: i16,
}

#[inline(never)]
fn invoice(records: Span<Payment>) -> i128 {
    let mut i = 0;
    let mut total = 0_i128;
    while i < records.len() {
        let Payment { principal, fee, tip } = *records.at(i);
        total += principal.into();
        total -= fee.into();
        total += tip.into();
        i += 1;
    };
    total
}

#[starknet::interface]
pub trait ILedger<T> {
    fn settle(ref self: T, records: Span<Payment>) -> i128;
    fn total(self: @T) -> i128;
}

#[starknet::contract]
mod ledger {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};
    use super::Payment;

    #[storage]
    struct Storage {
        settled: i128,
    }

    #[abi(embed_v0)]
    impl Ledger of super::ILedger<ContractState> {
        fn settle(ref self: ContractState, records: Span<Payment>) -> i128 {
            let settled = self.settled.read() + super::invoice(records);
            self.settled.write(settled);
            settled
        }

        fn total(self: @ContractState) -> i128 {
            self.settled.read()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{Payment, ILedgerDispatcherTrait, ILedgerLibraryDispatcher, ledger};

    fn run(n: u32, expected: i128) {
        let ledger = ILedgerLibraryDispatcher { class_hash: ledger::TEST_CLASS_HASH };
        let initial = Payment { principal: 255, fee: 255, tip: 255 };
        assert!(ledger.settle(array![initial].span()) == 255);
        let mut records = array![];
        for i in 0..n {
            let value: i16 = i.try_into().unwrap();
            records.append(Payment { principal: value, fee: 255 - value, tip: value });
        }
        assert!(ledger.settle(records.span()) == expected);
        assert!(ledger.total() == expected);
    }

    #[test]
    fn empty() {
        run(0, 255);
    }

    #[test]
    fn one() {
        run(1, 0);
    }

    #[test]
    fn batch() {
        run(64, -10017);
    }

    #[test]
    fn large() {
        run(256, 32895);
    }

    #[test]
    fn single() {
        let ledger = ILedgerLibraryDispatcher { class_hash: ledger::TEST_CLASS_HASH };
        let row = Payment { principal: 0, fee: 0, tip: 0 };
        assert!(ledger.settle(array![row].span()) == 0);
        assert!(ledger.total() == 0);
    }
}
