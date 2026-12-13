#[starknet::interface]
pub trait ILedger<T> {
    fn open(ref self: T, balance: i128);
    fn adjust(ref self: T, changes: Span<i32>) -> i64;
    fn reconcile(ref self: T, prices: Span<i64>, quantities: Span<i32>) -> i128;
    fn statement(self: @T) -> (i128, i128);
}

#[starknet::contract]
mod ledger {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};

    #[storage]
    struct Storage {
        balance: i128,
        last_change: i128,
    }

    #[abi(embed_v0)]
    impl Ledger of super::ILedger<ContractState> {
        fn open(ref self: ContractState, balance: i128) {
            self.balance.write(self.balance.read() + balance);
        }

        fn adjust(ref self: ContractState, changes: Span<i32>) -> i64 {
            let mut i = 0;
            let mut total = 0_i64;
            while i < changes.len() {
                let delta: i64 = (*changes.at(i)).into();
                total += delta;
                i += 1;
            };
            self.balance.write(self.balance.read() + total.into());
            self.last_change.write(total.into());
            total
        }

        fn reconcile(ref self: ContractState, prices: Span<i64>, quantities: Span<i32>) -> i128 {
            let mut i = 0;
            let mut total = 0_i128;
            while i < prices.len() {
                let price: i128 = (*prices.at(i)).into();
                let count: i128 = (*quantities.at(i)).into();
                total += price * count;
                i += 1;
            };
            self.balance.write(self.balance.read() + total);
            self.last_change.write(total);
            total
        }

        fn statement(self: @ContractState) -> (i128, i128) {
            (self.balance.read(), self.last_change.read())
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{ILedgerDispatcherTrait, ILedgerLibraryDispatcher, ledger};

    fn run(n: u32, expected: i64) {
        let contract = ILedgerLibraryDispatcher { class_hash: ledger::TEST_CLASS_HASH };
        contract.open(2500);
        let mut changes = array![];
        for i in 0..n {
            let k: i32 = i.try_into().unwrap();
            changes.append(k - 131);
        }
        assert!(contract.adjust(changes.span()) == expected);
        let delta: i128 = expected.into();
        assert!(contract.statement() == (2500 + delta, delta));
    }

    #[test]
    fn empty() { run(0, 0); }

    #[test]
    fn one() { run(1, -131); }

    #[test]
    fn batch_8() { run(8, -1020); }

    #[test]
    fn batch_96() { run(96, -8016); }

    #[test]
    fn batch_256() { run(256, -896); }

    #[test]
    fn weighted() {
        let contract = ILedgerLibraryDispatcher { class_hash: ledger::TEST_CLASS_HASH };
        contract.open(-3000);
        let mut prices = array![];
        let mut counts = array![];
        for i in 0..96_u32 {
            let k: i32 = i.try_into().unwrap();
            prices.append((k + 1).into());
            counts.append(k - 60);
        }
        assert!(contract.reconcile(prices.span(), counts.span()) == 15520);
        assert!(contract.statement() == (12520, 15520));
    }
}
