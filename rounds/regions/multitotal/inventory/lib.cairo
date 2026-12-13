#[starknet::interface]
pub trait IInventory<T> {
    fn record(ref self: T, lines: Span<(u32,i32)>) -> (u64,i64,i128);
    fn statement(self: @T) -> (u64,i64,i128);
}

#[starknet::contract]
mod inventory {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};

    #[storage]
    struct Storage {
        units: u64,
        price_change: i64,
        cost_change: i128,
    }

    #[abi(embed_v0)]
    impl Inventory of super::IInventory<ContractState> {
        fn record(ref self: ContractState, lines: Span<(u32,i32)>) -> (u64,i64,i128) {
            let mut units = 0_u64;
            let mut change = 0_i64;
            let mut cost = 0_i128;
            let mut i = 0;
            while i < lines.len() {
                let (quantity,delta) = *lines.at(i);
                let n:i128 = quantity.into();
                let p:i128 = delta.into();
                units += quantity.into();
                change += delta.into();
                cost += n*p;
                i += 1;
            };
            self.units.write(self.units.read() + units);
            self.price_change.write(self.price_change.read() + change);
            self.cost_change.write(self.cost_change.read() + cost);
            (units,change,cost)
        }

        fn statement(self: @ContractState) -> (u64,i64,i128) {
            (self.units.read(), self.price_change.read(), self.cost_change.read())
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{IInventoryDispatcherTrait, IInventoryLibraryDispatcher, inventory};

    fn run(n: u32, expected: (u64,i64,i128)) {
        let ledger = IInventoryLibraryDispatcher { class_hash: inventory::TEST_CLASS_HASH };
        let mut lines = array![];
        for i in 0..n {
            let k:i32 = i.try_into().unwrap();
            lines.append((i+1,k-47));
        }
        assert!(ledger.record(lines.span()) == expected);
        assert!(ledger.statement() == expected);
    }

    #[test]
    fn batch_0() { run(0, (0,0,0)); }

    #[test]
    fn batch_1() { run(1, (1,-47,-47)); }

    #[test]
    fn batch_2() { run(2, (3,-93,-139)); }

    #[test]
    fn batch_8() { run(8, (36,-348,-1524)); }

    #[test]
    fn batch_32() { run(32, (528,-1008,-13904)); }

    #[test]
    fn batch_96() { run(96, (4656,48,76048)); }

    #[test]
    fn batch_256() { run(256, (32896,20608,4046208)); }

}
