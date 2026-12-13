#[starknet::interface]
pub trait ISettlement<T> {
    fn fund(ref self: T, amount: u256);
    fn debit(ref self: T, items: Span<u32>) -> u256;
    fn distribute(ref self: T, items: Span<u256>) -> u256;
    fn statement(self: @T) -> (u256,u256);
}

#[starknet::contract]
mod settlement {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};

    #[storage]
    struct Storage {
        available: u256,
        last_total: u256,
    }

    #[abi(embed_v0)]
    impl Settlement of super::ISettlement<ContractState> {
        fn fund(ref self: ContractState, amount: u256) {
            self.available.write(self.available.read() + amount);
        }

        fn debit(ref self: ContractState, items: Span<u32>) -> u256 {
            let mut balance = self.available.read();
            let mut paid = 0_u256;
            for item in items {
                let amount: u256 = (*item).into();
                balance -= amount;
                paid += amount;
            };
            self.available.write(balance);
            self.last_total.write(paid);
            paid
        }

        fn distribute(ref self: ContractState, items: Span<u256>) -> u256 {
            let mut balance = self.available.read();
            let mut paid = 0_u256;
            for item in items {
                let amount = *item;
                balance = balance - amount;
                paid = paid + amount;
            };
            self.available.write(balance);
            self.last_total.write(paid);
            paid
        }

        fn statement(self: @ContractState) -> (u256,u256) {
            (self.available.read(), self.last_total.read())
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{ISettlementDispatcherTrait,ISettlementLibraryDispatcher,settlement};

    fn run(n: u32, expected: u256) {
        let contract=ISettlementLibraryDispatcher { class_hash: settlement::TEST_CLASS_HASH };
        contract.fund(65536);
        let mut items=array![];
        for i in 0..n {
            items.append(i+1);
        }
        assert!(contract.debit(items.span())==expected);
        assert!(contract.statement()==(65536-expected,expected));
    }

    #[test]
    fn empty(){run(0,0);}

    #[test]
    fn one(){run(1,1);}

    #[test]
    fn batch_8(){run(8,36);}

    #[test]
    fn batch_96(){run(96,4656);}

    #[test]
    fn batch_256(){run(256,32896);}

    #[test]
    fn full_width(){
        let contract=ISettlementLibraryDispatcher { class_hash: settlement::TEST_CLASS_HASH };
        contract.fund(u256{low:0,high:192});
        let mut items=array![];
        for _ in 0..96_u32 {
            items.append(u256{low:0xffffffffffffffffffffffffffffffff,high:1});
        }
        let expected=u256{low:0xffffffffffffffffffffffffffffffa0,high:191};
        assert!(contract.distribute(items.span())==expected);
        assert!(contract.statement()==(96,expected));
    }
}
