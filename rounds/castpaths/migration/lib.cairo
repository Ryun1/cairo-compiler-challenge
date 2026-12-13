// A signed ledger import runs both decoders during a schema migration.
// Persist the new total only after validating the entire batch.
#[derive(Copy, Drop, Serde)]
pub struct Entry {
    amount: felt252,
    discount: felt252,
    premium: felt252,
}

#[derive(Copy, Drop)]
struct Adjustment {
    amount: i64,
    discount: i32,
    premium: u32,
}

#[inline(always)]
fn legacy(entry: Entry) -> Option<Adjustment> {
    Some(Adjustment {
        amount: entry.amount.try_into()?,
        discount: entry.discount.try_into()?,
        premium: entry.premium.try_into()?,
    })
}

#[inline(always)]
fn current(entry: Entry) -> Option<i128> {
    let amount: i128 = entry.amount.try_into()?;
    let discount: i128 = entry.discount.try_into()?;
    let premium: i128 = entry.premium.try_into()?;
    Some(amount - discount + premium)
}

#[starknet::interface]
pub trait IImport<T> {
    fn import(ref self: T, entries: Span<Entry>) -> Option<i128>;
    fn balance(self: @T) -> i128;
}

#[starknet::contract]
mod ledger {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};
    use super::{Entry, legacy, current};

    #[storage]
    struct Storage {
        total: i128,
    }

    #[abi(embed_v0)]
    impl Import of super::IImport<ContractState> {
        fn import(ref self: ContractState, entries: Span<Entry>) -> Option<i128> {
            let mut total = self.total.read();
            for entry in entries {
                let old = legacy(*entry)?;
                let adjusted = current(*entry)?;
                let legacy_amount: i128 = old.amount.into();
                if adjusted != legacy_amount - old.discount.into() + old.premium.into() {
                    return None;
                }
                total += adjusted;
            }
            self.total.write(total);
            Some(total)
        }

        fn balance(self: @ContractState) -> i128 {
            self.total.read()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{Entry, IImportDispatcherTrait, IImportLibraryDispatcher, ledger};

    fn run(n: u32, expected: i128, bad: Option<Entry>) {
        let contract = IImportLibraryDispatcher { class_hash: ledger::TEST_CLASS_HASH };
        let start = Entry { amount: 200, discount: 5, premium: 2 };
        assert!(contract.import(array![start].span()) == Some(197));
        let mut rows = array![];
        for i in 0..n {
            rows.append(Entry { amount: i.into(), discount: 30, premium: 20 });
        }
        if let Some(entry) = bad {
            rows.append(entry);
            assert!(contract.import(rows.span()).is_none());
        } else {
            assert!(contract.import(rows.span()) == Some(expected));
        }
        assert!(contract.balance() == expected);
    }

    #[test]
    fn empty() {
        run(0, 197, None);
    }

    #[test]
    fn one() {
        run(1, 187, None);
    }

    #[test]
    fn batch() {
        run(96, 3797, None);
    }

    #[test]
    fn large() {
        run(256, 30277, None);
    }

    #[test]
    fn negative() {
        let contract = IImportLibraryDispatcher { class_hash: ledger::TEST_CLASS_HASH };
        let row = Entry { amount: -9223372036854775808, discount: -2147483648, premium: 4294967295 };
        assert!(contract.import(array![row].span()) == Some(-9223372030412324865));
        assert!(contract.balance() == -9223372030412324865);
    }

    #[test]
    fn amount() {
        run(0, 197, Some(Entry { amount: 9223372036854775808, discount: 0, premium: 0 }));
    }

    #[test]
    fn discount() {
        run(95, 197, Some(Entry { amount: 123, discount: -2147483649, premium: 0 }));
    }

    #[test]
    fn premium() {
        run(95, 197, Some(Entry { amount: -451, discount: 3, premium: -1 }));
    }
}
