#[derive(Copy, Drop, Serde)]
pub struct Shift {
    hourly: i64,
    adjustment: i8,
}

#[starknet::interface]
pub trait ILedger<T> {
    fn post(ref self: T, shifts: Span<Shift>) -> i128;
    fn balance(self: @T) -> i128;
}

#[starknet::contract]
mod ledger {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};
    use super::Shift;

    #[storage]
    struct Storage {
        due: i128,
    }

    #[abi(embed_v0)]
    impl Ledger of super::ILedger<ContractState> {
        fn post(ref self: ContractState, shifts: Span<Shift>) -> i128 {
            let mut amount = self.due.read();
            for shift in shifts {
                let Shift { hourly, adjustment } = *shift;
                let r: i128 = hourly.into();
                let d: i128 = adjustment.into();
                amount = amount + r + r + r + r + r + r + r + r;
                amount = amount - 128 - d - 128;
            }
            self.due.write(amount);
            amount
        }

        fn balance(self: @ContractState) -> i128 {
            self.due.read()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{Shift, ILedgerDispatcherTrait, ILedgerLibraryDispatcher, ledger};

    fn run(count: u32, expected: i128) {
        let contract = ILedgerLibraryDispatcher { class_hash: ledger::TEST_CLASS_HASH };
        let start = Shift { hourly: 41, adjustment: -4 };
        assert!(contract.post(array![start].span()) == 76);
        let mut shifts = array![];
        for i in 0..count {
            shifts.append(Shift { hourly: i.into(), adjustment: 7 });
        }
        assert!(contract.post(shifts.span()) == expected);
        assert!(contract.balance() == expected);
    }

    #[test]
    fn empty() {
        run(0, 76);
    }

    #[test]
    fn one() {
        run(1, -187);
    }

    #[test]
    fn batch() {
        run(64, -628);
    }

    #[test]
    fn large() {
        run(256, 193868);
    }

    #[test]
    fn ceiling() {
        let contract = ILedgerLibraryDispatcher { class_hash: ledger::TEST_CLASS_HASH };
        let shift = Shift { hourly: 9223372036854775807, adjustment: -128 };
        assert!(contract.post(array![shift].span()) == 73786976294838206328);
        assert!(contract.balance() == 73786976294838206328);
    }
}
