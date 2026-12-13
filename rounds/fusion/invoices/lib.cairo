#[derive(Copy, Drop, Serde)]
pub struct Invoice {
    goods: u64,
    freight: u64,
    duty: u64,
    tax: u64,
}

#[starknet::interface]
pub trait ILedger<T> {
    fn charge(ref self: T, invoices: Span<Invoice>) -> u64;
    fn balance(self: @T) -> u64;
}

#[starknet::contract]
mod ledger {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};
    use super::Invoice;

    #[storage]
    struct Storage {
        due: u64,
    }

    #[abi(embed_v0)]
    impl Ledger of super::ILedger<ContractState> {
        fn charge(ref self: ContractState, invoices: Span<Invoice>) -> u64 {
            let mut amount = self.due.read();
            for invoice in invoices {
                let Invoice { goods, freight, duty, tax } = *invoice;
                amount = amount + goods + freight + duty + tax;
            }
            self.due.write(amount);
            amount
        }

        fn balance(self: @ContractState) -> u64 {
            self.due.read()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{Invoice, ILedgerDispatcherTrait, ILedgerLibraryDispatcher, ledger};

    fn run(count: u32, expected: u64) {
        let contract = ILedgerLibraryDispatcher { class_hash: ledger::TEST_CLASS_HASH };
        let start = Invoice { goods: 200, freight: 3, duty: 5, tax: 7 };
        assert!(contract.charge(array![start].span()) == 215);
        let mut invoices = array![];
        for i in 0..count {
            invoices.append(Invoice { goods: i.into(), freight: 10, duty: 20, tax: 30 });
        }
        assert!(contract.charge(invoices.span()) == expected);
        assert!(contract.balance() == expected);
    }

    #[test]
    fn one() {
        run(1, 275);
    }

    #[test]
    fn batch() {
        run(64, 6071);
    }

    #[test]
    fn ceiling() {
        let contract = ILedgerLibraryDispatcher { class_hash: ledger::TEST_CLASS_HASH };
        let invoice = Invoice {
            goods: 18446744073709551609, freight: 1, duty: 2, tax: 3,
        };
        assert!(contract.charge(array![invoice].span()) == 18446744073709551615);
        assert!(contract.balance() == 18446744073709551615);
    }
}
